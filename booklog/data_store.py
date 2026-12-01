"""CSV 기반 로컬 저장소와 ZIP 백업/복원을 제공합니다."""

from __future__ import annotations

import io
import logging
import os
import shutil
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"
COVERS_DIR = DATA_DIR / "covers"
BACKUP_DIR = DATA_DIR / "_backup"
ENCODING = "utf-8-sig"

SCHEMAS: dict[str, tuple[str, ...]] = {
    "books": (
        "book_id", "title", "author", "genre", "tags", "total_pages",
        "current_page", "status", "start_date", "finish_date", "cover_path",
    ),
    "sessions": (
        "session_id", "book_id", "start_dt", "end_dt", "minutes",
        "pages_read", "source",
    ),
    "ratings": ("book_id", "rating", "rated_at"),
    "reviews": ("book_id", "one_line", "updated_at"),
    "quotes": ("quote_id", "book_id", "text", "page", "created_at"),
    "settings": ("key", "value"),
    "candidates": ("title", "author", "genre", "tags"),
}
APP_TABLES = tuple(name for name in SCHEMAS if name != "candidates")
BACKUP_CSV_NAMES = {f"{name}.csv" for name in SCHEMAS}


def init_data() -> bool:
    """필수 디렉터리와 빈 테이블 CSV를 준비하고 후보 파일의 존재 여부를 반환합니다."""
    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for name in APP_TABLES:
        path = DATA_DIR / f"{name}.csv"
        if not path.exists():
            pd.DataFrame(columns=SCHEMAS[name]).to_csv(
                path, index=False, encoding=ENCODING
            )
    return (DATA_DIR / "candidates.csv").is_file()


def _validate_table_name(name: str) -> str:
    """이름이 알려진 테이블인지 확인하고 파일 이름을 반환합니다."""
    if name not in SCHEMAS:
        raise ValueError(f"알 수 없는 테이블입니다: {name}")
    return name


def _csv_value(value: object) -> str:
    """CSV 셀 값을 문자열로 변환하고 None은 빈 문자열로 저장합니다."""
    return "" if value is None else str(value)


def read_table(name: str) -> pd.DataFrame:
    """지정한 CSV를 매번 읽어 데이터프레임으로 반환합니다."""
    table = _validate_table_name(name)
    path = DATA_DIR / f"{table}.csv"
    if table == "candidates" and not path.exists():
        return pd.DataFrame(columns=SCHEMAS[table])
    if not path.exists():
        raise FileNotFoundError(f"테이블 파일이 없습니다: {path.name}")
    try:
        return pd.read_csv(
            path,
            encoding=ENCODING,
            dtype=str,
            keep_default_na=False,
        )
    except pd.errors.EmptyDataError:
        if table == "candidates":
            raise
        logging.getLogger(__name__).warning(
            "%s is empty; treating it as a table with no rows", path.name
        )
        return pd.DataFrame(columns=SCHEMAS[table])


def write_table(name: str, df: pd.DataFrame) -> None:
    """테이블 CSV를 임시 파일에 기록한 뒤 원자적으로 교체합니다."""
    table = _validate_table_name(name)
    if table == "candidates":
        raise ValueError("추천 후보 파일은 앱에서 수정할 수 없습니다.")
    expected = list(SCHEMAS[table])
    if list(df.columns) != expected:
        raise ValueError(f"{table}.csv 열은 다음 순서여야 합니다: {expected}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target = DATA_DIR / f"{table}.csv"
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{table}_", suffix=".tmp", dir=DATA_DIR
    )
    try:
        with os.fdopen(fd, "w", encoding=ENCODING, newline="") as temp_file:
            df.to_csv(temp_file, index=False)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def add_row(name: str, row: dict[str, object]) -> pd.DataFrame:
    """테이블에 행 하나를 추가하고 갱신된 데이터프레임을 반환합니다."""
    table = _validate_table_name(name)
    if table == "candidates":
        raise ValueError("추천 후보 파일은 앱에서 수정할 수 없습니다.")
    frame = read_table(table)
    new_frame = pd.concat(
        [
            frame,
            pd.DataFrame(
                [
                    {
                        column: _csv_value(row.get(column, ""))
                        for column in SCHEMAS[table]
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    write_table(table, new_frame)
    return new_frame


def update_row(
    name: str, key_column: str, key_value: object, updates: dict[str, object]
) -> pd.DataFrame:
    """키 값과 일치하는 행을 수정하고 갱신된 데이터프레임을 반환합니다."""
    table = _validate_table_name(name)
    if table == "candidates":
        raise ValueError("추천 후보 파일은 앱에서 수정할 수 없습니다.")
    if key_column not in SCHEMAS[table]:
        raise ValueError(f"잘못된 키 열입니다: {key_column}")
    invalid_columns = set(updates) - set(SCHEMAS[table])
    if invalid_columns:
        raise ValueError(f"잘못된 열입니다: {', '.join(sorted(invalid_columns))}")
    frame = read_table(table)
    mask = frame[key_column] == str(key_value)
    for column, value in updates.items():
        frame.loc[mask, column] = _csv_value(value)
    write_table(table, frame)
    return frame


def upsert_row(
    name: str, key_column: str, row: dict[str, object]
) -> pd.DataFrame:
    """키 열 값이 있으면 행을 갱신하고 없으면 추가합니다."""
    table = _validate_table_name(name)
    if table == "candidates":
        raise ValueError("추천 후보 파일은 앱에서 수정할 수 없습니다.")
    if key_column not in SCHEMAS[table] or key_column not in row:
        raise ValueError(f"키 열과 키 값이 필요합니다: {key_column}")
    frame = read_table(table)
    mask = frame[key_column] == str(row[key_column])
    if mask.any():
        for column, value in row.items():
            if column not in SCHEMAS[table]:
                raise ValueError(f"잘못된 열입니다: {column}")
            frame.loc[mask, column] = _csv_value(value)
    else:
        frame = pd.concat(
            [
                frame,
                pd.DataFrame(
                    [
                        {
                            column: _csv_value(row.get(column, ""))
                            for column in SCHEMAS[table]
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )
    write_table(table, frame)
    return frame


def delete_rows(
    name: str, key_column: str, key_value: object
) -> pd.DataFrame:
    """키 값과 일치하는 행을 삭제하고 갱신된 데이터프레임을 반환합니다."""
    table = _validate_table_name(name)
    if table == "candidates":
        raise ValueError("추천 후보 파일은 앱에서 수정할 수 없습니다.")
    if key_column not in SCHEMAS[table]:
        raise ValueError(f"잘못된 키 열입니다: {key_column}")
    frame = read_table(table)
    frame = frame.loc[frame[key_column] != str(key_value)].reset_index(drop=True)
    write_table(table, frame)
    return frame


def new_id() -> str:
    """UUID v4의 앞 8자리를 소문자 문자열로 반환합니다."""
    return str(uuid.uuid4())[:8]


def get_setting(key: str, default: str | None = None) -> str | None:
    """설정 키의 값을 반환하고 키가 없으면 기본값을 반환합니다."""
    settings = read_table("settings")
    matches = settings.loc[settings["key"] == key, "value"]
    return str(matches.iloc[-1]) if not matches.empty else default


def set_setting(key: str, value: str) -> None:
    """설정 키의 값을 저장하거나 기존 값을 교체합니다."""
    upsert_row("settings", "key", {"key": key, "value": value})


def delete_book_cascade(book_id: str) -> None:
    """책과 연결된 기록을 지우고 안전한 covers 내부 표지 파일을 삭제합니다."""
    books = read_table("books")
    matches = books.loc[books["book_id"] == book_id, "cover_path"]
    raw_path = str(matches.iloc[0]).strip() if not matches.empty else ""
    for table in ("books", "sessions", "ratings", "reviews", "quotes"):
        delete_rows(table, "book_id", book_id)
    if not raw_path:
        return
    candidate = (DATA_DIR / raw_path).resolve()
    covers_root = COVERS_DIR.resolve()
    if candidate.is_relative_to(covers_root) and candidate.is_file():
        candidate.unlink()


def make_backup_zip() -> bytes:
    """현재 CSV와 표지 디렉터리를 ZIP 바이트로 반환합니다."""
    init_data()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(DATA_DIR.glob("*.csv")):
            archive.write(path, arcname=path.name)
        if COVERS_DIR.exists():
            for path in sorted(COVERS_DIR.rglob("*")):
                if path.is_file():
                    archive.write(path, arcname=path.relative_to(DATA_DIR).as_posix())
    return output.getvalue()


def _validate_backup(archive: zipfile.ZipFile) -> tuple[dict[str, bytes], dict[str, bytes]]:
    """ZIP 내부 CSV와 표지 경로를 검증해 복원할 파일 바이트를 반환합니다."""
    csv_files: dict[str, bytes] = {}
    cover_files: dict[str, bytes] = {}
    seen_names: set[str] = set()
    for info in archive.infolist():
        if info.is_dir():
            continue
        path = PurePosixPath(info.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in info.filename:
            raise ValueError(f"안전하지 않은 파일 경로입니다: {info.filename}")
        if info.filename in seen_names:
            raise ValueError(f"중복된 파일이 있습니다: {info.filename}")
        seen_names.add(info.filename)
        content = archive.read(info)
        if path.parent == PurePosixPath(".") and path.suffix.lower() == ".csv":
            if path.name not in BACKUP_CSV_NAMES:
                raise ValueError(f"지원하지 않는 CSV 파일입니다: {path.name}")
            table = path.stem
            try:
                header = pd.read_csv(
                    io.BytesIO(content), encoding=ENCODING, nrows=0
                ).columns.tolist()
            except (
                UnicodeDecodeError,
                pd.errors.EmptyDataError,
                pd.errors.ParserError,
                ValueError,
            ) as exc:
                raise ValueError(f"{path.name} 파일을 읽을 수 없습니다.") from exc
            if header != list(SCHEMAS[table]):
                raise ValueError(f"{path.name} 헤더가 스키마와 일치하지 않습니다.")
            csv_files[path.name] = content
        elif len(path.parts) > 1 and path.parts[0] == "covers":
            cover_files[path.as_posix()] = content
        else:
            raise ValueError(f"지원하지 않는 백업 파일입니다: {info.filename}")
    required = {f"{name}.csv" for name in APP_TABLES}
    missing = required - csv_files.keys()
    if missing:
        raise ValueError(f"필수 CSV가 없습니다: {', '.join(sorted(missing))}")
    return csv_files, cover_files


def restore_backup_zip(file_bytes: bytes) -> tuple[bool, str]:
    """ZIP 검증 후 현재 데이터를 백업하고 유효한 파일을 복원합니다."""
    staging_dir: Path | None = None
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
            csv_files, cover_files = _validate_backup(archive)
        staging_dir = Path(tempfile.mkdtemp(prefix="booklog_restore_"))
        for name, content in csv_files.items():
            (staging_dir / name).write_bytes(content)
        staged_covers = staging_dir / "covers"
        for name, content in cover_files.items():
            relative = PurePosixPath(name).relative_to("covers")
            target = staged_covers.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = BACKUP_DIR / timestamp
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        if backup_path.exists():
            backup_path = BACKUP_DIR / f"{timestamp}_{new_id()}"
        if DATA_DIR.exists():
            shutil.copytree(
                DATA_DIR,
                backup_path,
                ignore=shutil.ignore_patterns("_backup"),
            )
        else:
            backup_path.mkdir(parents=True)

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for name in csv_files:
            os.replace(staging_dir / name, DATA_DIR / name)
        if "candidates.csv" not in csv_files:
            (DATA_DIR / "candidates.csv").unlink(missing_ok=True)
        if COVERS_DIR.exists():
            shutil.rmtree(COVERS_DIR)
        if staged_covers.exists():
            os.replace(staged_covers, COVERS_DIR)
        else:
            COVERS_DIR.mkdir(parents=True, exist_ok=True)
        return True, "백업 데이터를 성공적으로 복원했습니다."
    except (zipfile.BadZipFile, OSError, RuntimeError, ValueError, KeyError) as exc:
        return False, f"백업을 복원하지 못했습니다: {exc}"
    finally:
        if staging_dir is not None:
            shutil.rmtree(staging_dir, ignore_errors=True)
