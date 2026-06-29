#!/usr/bin/env python3
"""
Compliance-oriented HTML crawler for public company listings on masothue.com.

This script intentionally uses only public HTML pages, respects robots.txt,
and does not call /Ajax/* endpoints. It collects only values already visible
in the returned HTML.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import logging
import random
import re
import sys
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlparse, urlunparse
from urllib import robotparser

import requests

try:
    from bs4 import BeautifulSoup
except ImportError:  # Keep --help usable before dependencies are installed.
    BeautifulSoup = None  # type: ignore[assignment]


BASE_URL = "https://masothue.com"
LIST_PATH = "/tra-cuu-ma-so-thue-doanh-nghiep-moi-thanh-lap/"
LIST_URL = urljoin(BASE_URL, LIST_PATH)
HANOI_URL = "https://masothue.com/tra-cuu-ma-so-thue-theo-tinh/ha-noi-7"
HAIPHONG_URL = "https://masothue.com/tra-cuu-ma-so-thue-theo-tinh/hai-phong-99"
DISALLOWED_PREFIXES = ("/Ajax/",)
TARGET_REGION_MARKERS = ("ha noi", "hai phong")

CSV_FIELDS = [
    "ma_so_thue",
    "ten_doanh_nghiep",
    "dia_chi_thue",
    "dia_chi",
    "tinh_trang",
    "ten_quoc_te",
    "ten_viet_tat",
    "nguoi_dai_dien",
    "dien_thoai",
    "ngay_hoat_dong",
    "quan_ly_boi",
    "loai_hinh",
    "nganh_nghe_chinh",
    "link_chi_tiet",
    "cap_nhat_lan_cuoi",
    "raw_fields_json",
    "source_url",
    "source_page",
    "crawled_at",
]


@dataclass
class Company:
    ma_so_thue: str
    ten_doanh_nghiep: str
    dia_chi_thue: str = ""
    dia_chi: str = ""
    tinh_trang: str = ""
    ten_quoc_te: str = ""
    ten_viet_tat: str = ""
    nguoi_dai_dien: str = ""
    dien_thoai: str = ""
    ngay_hoat_dong: str = ""
    quan_ly_boi: str = ""
    loai_hinh: str = ""
    nganh_nghe_chinh: str = ""
    link_chi_tiet: str = ""
    cap_nhat_lan_cuoi: str = ""
    raw_fields_json: str = ""
    source_url: str = LIST_URL
    source_page: int = 1
    crawled_at: str = field(default_factory=lambda: dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))

    def as_dict(self) -> dict[str, str | int]:
        return {field_name: getattr(self, field_name) for field_name in CSV_FIELDS}


@dataclass(frozen=True)
class SourceSpec:
    url: str
    pages: int
    kind: str


@dataclass
class CycleStats:
    seen: int = 0
    new: int = 0
    errors: int = 0
    sources: int = 0
    areas_discovered: int = 0


class CrawlBlocked(RuntimeError):
    pass


class SingleInstanceLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.handle = None

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+b")
        self.handle.seek(0, 2)
        if self.handle.tell() == 0:
            self.handle.write(b"0")
            self.handle.flush()
        self.handle.seek(0)

        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError) as exc:
            self.handle.close()
            self.handle = None
            raise RuntimeError(
                f"Another crawler instance is already running (lock: {self.path})"
            ) from exc

    def release(self) -> None:
        if self.handle is None:
            return
        try:
            self.handle.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def normalize_label(value: str) -> str:
    value = clean_text(value).lower()
    value = value.replace("\u0111", "d").replace("\u0110", "d")
    value = "".join(
        ch for ch in unicodedata.normalize("NFD", value) if unicodedata.category(ch) != "Mn"
    )
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def build_list_url(base_url: str, page: int) -> str:
    parsed = urlparse(base_url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if page <= 1:
        query.pop("page", None)
    else:
        query["page"] = str(page)
    return urlunparse(parsed._replace(query=urlencode(query)))


def canonical_url(url: str) -> str:
    parsed = urlparse(urljoin(BASE_URL, url))
    return urlunparse(parsed._replace(query="", fragment=""))


def extract_tax_id_from_url(url: str) -> str:
    match = re.search(r"/(\d{10,14}(?:-\d{3})?)(?:-|$)", urlparse(url).path)
    return match.group(1) if match else ""


def is_site_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and parsed.netloc.endswith("masothue.com")


def ensure_supported_url(url: str) -> None:
    parsed = urlparse(url)
    if not is_site_url(url):
        raise CrawlBlocked(f"Refusing non-masothue URL: {url}")
    for prefix in DISALLOWED_PREFIXES:
        if parsed.path.startswith(prefix):
            raise CrawlBlocked(f"Refusing disallowed endpoint: {url}")


class RobotsGuard:
    def __init__(self, user_agent: str, timeout: int) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.parser = robotparser.RobotFileParser()

    def load(self) -> None:
        robots_url = urljoin(BASE_URL, "/robots.txt")
        logging.info("Loading robots.txt: %s", robots_url)
        response = requests.get(
            robots_url,
            headers={"User-Agent": self.user_agent},
            timeout=self.timeout,
        )
        response.raise_for_status()
        self.parser.parse(response.text.splitlines())

    def assert_allowed(self, url: str) -> None:
        ensure_supported_url(url)
        if not self.parser.can_fetch(self.user_agent, url):
            raise CrawlBlocked(f"robots.txt disallows fetching: {url}")


class Fetcher:
    def __init__(
        self,
        session: requests.Session,
        robots: RobotsGuard,
        timeout: int,
        delay_min: float,
        delay_max: float,
        max_retries: int,
    ) -> None:
        self.session = session
        self.robots = robots
        self.timeout = timeout
        self.delay_min = delay_min
        self.delay_max = delay_max
        self.max_retries = max_retries

    def polite_sleep(self) -> None:
        delay = random.uniform(self.delay_min, self.delay_max)
        logging.debug("Sleeping %.2fs", delay)
        time.sleep(delay)

    def get_html(self, url: str) -> str:
        self.robots.assert_allowed(url)
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 2):
            if attempt > 1:
                self.polite_sleep()

            try:
                response = self.session.get(url, timeout=self.timeout)
                status = response.status_code

                if status in {401, 403}:
                    raise CrawlBlocked(f"Access denied by server ({status}) for {url}")
                if status == 429:
                    retry_after = response.headers.get("Retry-After")
                    wait_seconds = int(retry_after) if retry_after and retry_after.isdigit() else 60
                    logging.warning("429 rate limited. Waiting %ss before retry.", wait_seconds)
                    time.sleep(wait_seconds)
                    response.raise_for_status()
                if 500 <= status <= 599:
                    response.raise_for_status()

                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "")
                if "text/html" not in content_type:
                    raise CrawlBlocked(f"Expected HTML, got {content_type!r} for {url}")
                return response.text
            except CrawlBlocked:
                raise
            except Exception as exc:  # requests can raise several transport errors.
                last_error = exc
                logging.warning("Fetch failed attempt %s/%s for %s: %s", attempt, self.max_retries + 1, url, exc)

        raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def parse_listing_container(container, source_page: int, source_url: str) -> list[Company]:
    companies: list[Company] = []
    for entry in container.select("div[data-prefetch]"):
        title_link = entry.select_one("h3 a[href]")
        if not title_link:
            continue

        detail_url = urljoin(BASE_URL, title_link.get("href", ""))
        tax_id = extract_tax_id_from_url(detail_url)
        if not tax_id:
            continue

        representative = ""
        rep_icon = entry.select_one(".fa-user")
        if rep_icon:
            rep_parent = rep_icon.parent
            rep_link = rep_parent.select_one("em a") if rep_parent else None
            representative = clean_text(rep_link.get_text(" ", strip=True) if rep_link else rep_parent.get_text(" ", strip=True))
            if normalize_label(representative).startswith("nguoi dai dien"):
                representative = re.sub(r"^[^:]+:\s*", "", representative).strip()

        address_node = entry.find("address")
        address = clean_text(address_node.get_text(" ", strip=True) if address_node else "")

        companies.append(
            Company(
                ma_so_thue=tax_id,
                ten_doanh_nghiep=clean_text(title_link.get_text(" ", strip=True)),
                dia_chi=address,
                nguoi_dai_dien=representative,
                link_chi_tiet=detail_url,
                source_url=source_url,
                source_page=source_page,
            )
        )

    return companies


def parse_listing(html: str, source_page: int, source_url: str) -> list[Company]:
    if BeautifulSoup is None:
        raise RuntimeError("Missing dependency: run `python -m pip install -r requirements-masothue.txt`")
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one(".tax-listing")
    if not container:
        logging.warning("No .tax-listing block found on page %s", source_page)
        return []
    return parse_listing_container(container, source_page, source_url)


def discover_area_urls(html: str, province_url: str) -> list[str]:
    """Read public locality links from the province sidebar."""
    if BeautifulSoup is None:
        raise RuntimeError("Missing dependency: run `python -m pip install -r requirements-masothue.txt`")
    soup = BeautifulSoup(html, "html.parser")
    province_path = urlparse(canonical_url(province_url)).path
    selected_widget = None

    for widget in soup.select("aside.widget_categories"):
        title_link = widget.select_one(".widget-title a[href]")
        if title_link and urlparse(canonical_url(title_link.get("href", ""))).path == province_path:
            selected_widget = widget
            break

    if selected_widget is None:
        selected_widget = soup.select_one("aside.widget_categories")
    if selected_widget is None:
        logging.warning("No locality sidebar found for %s", province_url)
        return []

    urls: list[str] = []
    seen: set[str] = set()
    for link in selected_widget.select("li.cat-item a[href]"):
        url = canonical_url(link.get("href", ""))
        if url == canonical_url(province_url) or url in seen:
            continue
        ensure_supported_url(url)
        seen.add(url)
        urls.append(url)
    return urls


def is_target_region_company(company: Company) -> bool:
    searchable = normalize_label(f"{company.dia_chi_thue} {company.dia_chi}")
    return any(marker in searchable for marker in TARGET_REGION_MARKERS)


def parse_related_companies(html: str, source_page: int, source_url: str) -> list[Company]:
    """Parse same-locality/province blocks, excluding the nationwide updated block."""
    if BeautifulSoup is None:
        raise RuntimeError("Missing dependency: run `python -m pip install -r requirements-masothue.txt`")
    soup = BeautifulSoup(html, "html.parser")
    companies: list[Company] = []

    for container in soup.select(".tax-listing"):
        heading = container.find_previous(["h1", "h2", "h3", "h4"])
        heading_text = normalize_label(heading.get_text(" ", strip=True) if heading else "")
        if "moi cap nhat" in heading_text:
            continue
        for company in parse_listing_container(container, source_page, source_url):
            if is_target_region_company(company):
                companies.append(company)

    return companies


def extract_visible_phone(value: str) -> str:
    phones = re.findall(r"(?:\+?84|0)\d{8,10}", value.replace(" ", ""))
    return "; ".join(dict.fromkeys(phones))


def parse_detail(html: str, company: Company) -> Company:
    if BeautifulSoup is None:
        raise RuntimeError("Missing dependency: run `python -m pip install -r requirements-masothue.txt`")
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("table.table-taxinfo")
    if not table:
        logging.warning("No detail table found: %s", company.link_chi_tiet)
        return company

    rows: dict[str, str] = {}
    raw_rows: dict[str, str] = {}
    for tr in table.select("tbody tr"):
        cells = tr.find_all("td", recursive=False)
        if len(cells) < 2:
            continue
        original_label = clean_text(cells[0].get_text(" ", strip=True))
        label = normalize_label(original_label)
        value = clean_text(cells[1].get_text(" ", strip=True))
        if label and value:
            rows[label] = value
            raw_rows[original_label] = value

    table_text = clean_text(table.get_text(" ", strip=True))
    updated_at_matches = re.findall(r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}", table_text)
    if updated_at_matches:
        company.cap_nhat_lan_cuoi = updated_at_matches[-1]
        raw_rows["cap_nhat_lan_cuoi"] = company.cap_nhat_lan_cuoi

    company.ma_so_thue = rows.get("ma so thue", company.ma_so_thue)
    company.ten_doanh_nghiep = clean_text(table.select_one("thead th").get_text(" ", strip=True)) if table.select_one("thead th") else company.ten_doanh_nghiep
    company.dia_chi_thue = rows.get("dia chi thue", company.dia_chi_thue)
    company.dia_chi = rows.get("dia chi", company.dia_chi) or company.dia_chi_thue
    company.tinh_trang = rows.get("tinh trang", company.tinh_trang)
    company.ten_quoc_te = rows.get("ten quoc te", company.ten_quoc_te)
    company.ten_viet_tat = rows.get("ten viet tat", company.ten_viet_tat)
    company.nguoi_dai_dien = rows.get("nguoi dai dien", company.nguoi_dai_dien)
    company.dien_thoai = extract_visible_phone(rows.get("dien thoai", company.dien_thoai))
    company.ngay_hoat_dong = rows.get("ngay hoat dong", company.ngay_hoat_dong)
    company.quan_ly_boi = rows.get("quan ly boi", company.quan_ly_boi)
    company.loai_hinh = rows.get("loai hinh dn", company.loai_hinh)
    company.nganh_nghe_chinh = rows.get("nganh nghe chinh", company.nganh_nghe_chinh)
    company.raw_fields_json = json.dumps(raw_rows, ensure_ascii=False)
    return company


def read_existing_tax_ids(csv_path: Path) -> set[str]:
    if not csv_path.exists():
        return set()
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        return {clean_text(row.get("ma_so_thue")) for row in reader if clean_text(row.get("ma_so_thue"))}


def validate_csv_schema(csv_path: Path) -> None:
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        return
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        fieldnames = csv.DictReader(fh).fieldnames or []
    if fieldnames != CSV_FIELDS:
        raise ValueError(
            f"CSV schema mismatch in {csv_path}. Use a new --output file; "
            "the crawler will not append incompatible columns."
        )


def append_csv(csv_path: Path, companies: Iterable[Company]) -> int:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    exists = csv_path.exists() and csv_path.stat().st_size > 0
    rows = list(companies)
    if not rows:
        return 0

    with csv_path.open("a", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        if not exists:
            writer.writeheader()
        for company in rows:
            writer.writerow(company.as_dict())

    return len(rows)


def mysql_connection_from_dsn(dsn: str):
    parsed = urlparse(dsn)
    if parsed.scheme != "mysql":
        raise ValueError("MySQL DSN must look like mysql://user:password@host:3306/database")

    try:
        import mysql.connector
    except ImportError as exc:
        raise RuntimeError("Install mysql-connector-python to use --mysql-dsn") from exc

    return mysql.connector.connect(
        host=parsed.hostname or "localhost",
        port=parsed.port or 3306,
        user=unquote(parsed.username or ""),
        password=unquote(parsed.password or ""),
        database=(parsed.path or "/").lstrip("/"),
        charset="utf8mb4",
        use_unicode=True,
    )


def ensure_mysql_table(conn, table_name: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS `{table_name}` (
                ma_so_thue VARCHAR(20) PRIMARY KEY,
                ten_doanh_nghiep TEXT,
                dia_chi_thue TEXT,
                dia_chi TEXT,
                tinh_trang TEXT,
                ten_quoc_te TEXT,
                ten_viet_tat TEXT,
                nguoi_dai_dien TEXT,
                dien_thoai TEXT,
                ngay_hoat_dong DATE NULL,
                quan_ly_boi TEXT,
                loai_hinh TEXT,
                nganh_nghe_chinh TEXT,
                link_chi_tiet VARCHAR(512),
                cap_nhat_lan_cuoi DATETIME NULL,
                raw_fields_json LONGTEXT,
                source_url VARCHAR(512),
                source_page INT,
                crawled_at DATETIME
            ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
            """
        )
    conn.commit()


def normalize_mysql_date(value: str) -> str | None:
    if not value:
        return None
    match = re.match(r"^\d{4}-\d{2}-\d{2}$", value)
    return value if match else None


def upsert_mysql(conn, table_name: str, companies: Iterable[Company]) -> int:
    rows = list(companies)
    if not rows:
        return 0

    sql = f"""
        INSERT INTO `{table_name}` (
            ma_so_thue, ten_doanh_nghiep, dia_chi_thue, dia_chi, tinh_trang,
            ten_quoc_te, ten_viet_tat, nguoi_dai_dien, dien_thoai,
            ngay_hoat_dong, quan_ly_boi, loai_hinh, nganh_nghe_chinh,
            link_chi_tiet, cap_nhat_lan_cuoi, raw_fields_json, source_url,
            source_page, crawled_at
        ) VALUES (
            %(ma_so_thue)s, %(ten_doanh_nghiep)s, %(dia_chi_thue)s, %(dia_chi)s, %(tinh_trang)s,
            %(ten_quoc_te)s, %(ten_viet_tat)s, %(nguoi_dai_dien)s, %(dien_thoai)s,
            %(ngay_hoat_dong)s, %(quan_ly_boi)s, %(loai_hinh)s, %(nganh_nghe_chinh)s,
            %(link_chi_tiet)s, %(cap_nhat_lan_cuoi)s, %(raw_fields_json)s, %(source_url)s,
            %(source_page)s, %(crawled_at)s
        )
        ON DUPLICATE KEY UPDATE
            ten_doanh_nghiep = VALUES(ten_doanh_nghiep),
            dia_chi_thue = VALUES(dia_chi_thue),
            dia_chi = VALUES(dia_chi),
            tinh_trang = VALUES(tinh_trang),
            ten_quoc_te = VALUES(ten_quoc_te),
            ten_viet_tat = VALUES(ten_viet_tat),
            nguoi_dai_dien = VALUES(nguoi_dai_dien),
            dien_thoai = VALUES(dien_thoai),
            ngay_hoat_dong = VALUES(ngay_hoat_dong),
            quan_ly_boi = VALUES(quan_ly_boi),
            loai_hinh = VALUES(loai_hinh),
            nganh_nghe_chinh = VALUES(nganh_nghe_chinh),
            link_chi_tiet = VALUES(link_chi_tiet),
            cap_nhat_lan_cuoi = VALUES(cap_nhat_lan_cuoi),
            raw_fields_json = VALUES(raw_fields_json),
            source_url = VALUES(source_url),
            source_page = VALUES(source_page),
            crawled_at = VALUES(crawled_at)
    """

    payload = []
    for company in rows:
        row = company.as_dict()
        row["ngay_hoat_dong"] = normalize_mysql_date(str(row.get("ngay_hoat_dong", "")))
        row["cap_nhat_lan_cuoi"] = clean_text(str(row.get("cap_nhat_lan_cuoi", ""))) or None
        row["raw_fields_json"] = clean_text(str(row.get("raw_fields_json", ""))) or None
        row["crawled_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        payload.append(row)

    with conn.cursor() as cur:
        cur.executemany(sql, payload)
    conn.commit()
    return len(rows)


def setup_logging(log_file: Path, verbose: bool) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    level = logging.DEBUG if verbose else logging.INFO
    handlers: list[logging.Handler] = [
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_file, encoding="utf-8"),
    ]
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Polite HTML crawler for masothue.com public company listings."
    )
    parser.add_argument("--pages", type=int, default=1, help="Pages to crawl for each main source.")
    parser.add_argument("--area-pages", type=int, default=1, help="Pages to crawl for each discovered locality.")
    parser.add_argument("--output", default="data/masothue_companies.csv", help="CSV output path.")
    parser.add_argument("--source-url", action="append", default=[], help="Listing URL to crawl. Can be used multiple times.")
    parser.add_argument("--hanoi-haiphong", action="store_true", help="Crawl Hanoi and Hai Phong province listing URLs.")
    parser.add_argument(
        "--discover-areas",
        action="store_true",
        help="Discover and crawl all public district/ward/commune links in each province sidebar.",
    )
    parser.add_argument(
        "--max-area-sources",
        type=int,
        default=0,
        help="Limit discovered locality sources for testing; 0 means all.",
    )
    parser.add_argument(
        "--include-related",
        action="store_true",
        help="Include one hop of same-locality/province companies shown on public detail pages.",
    )
    parser.add_argument("--mysql-dsn", default="", help="Optional MySQL DSN: mysql://user:pass@host:3306/db")
    parser.add_argument("--mysql-table", default="masothue_companies", help="MySQL table name.")
    parser.add_argument("--fetch-details", action="store_true", help="Fetch each public detail page for all visible fields.")
    parser.add_argument(
        "--stop-when-page-known",
        action="store_true",
        help="Stop deeper pagination when a whole page is already stored; intended for recurring newest-first crawls.",
    )
    parser.add_argument(
        "--watch-minutes",
        type=float,
        default=0,
        help="Repeat crawl after this many minutes; 0 runs one cycle and exits.",
    )
    parser.add_argument(
        "--max-cycles",
        type=int,
        default=0,
        help="Maximum watch cycles; 0 means unlimited.",
    )
    parser.add_argument("--delay-min", type=float, default=3.0, help="Minimum delay between requests.")
    parser.add_argument("--delay-max", type=float, default=8.0, help="Maximum delay between requests.")
    parser.add_argument("--timeout", type=int, default=20, help="HTTP timeout in seconds.")
    parser.add_argument("--max-retries", type=int, default=2, help="Retries for transient failures.")
    parser.add_argument("--contact-email", default="", help="Contact email included in User-Agent.")
    parser.add_argument("--log-file", default="logs/masothue_crawler.log", help="Log file path.")
    parser.add_argument(
        "--lock-file",
        default="data/masothue_crawler.lock",
        help="Single-instance lock path to prevent concurrent crawler processes.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logs.")
    parser.add_argument("--dry-run", action="store_true", help="Parse and log records without writing storage.")
    parser.add_argument(
        "--i-have-permission",
        action="store_true",
        help="Required for live crawl: confirms you have permission/legal basis for this use.",
    )
    return parser.parse_args()


def validate_args(args: argparse.Namespace) -> None:
    if args.pages < 1:
        raise ValueError("--pages must be >= 1")
    if args.area_pages < 1:
        raise ValueError("--area-pages must be >= 1")
    if args.max_area_sources < 0:
        raise ValueError("--max-area-sources must be >= 0")
    if args.watch_minutes < 0:
        raise ValueError("--watch-minutes must be >= 0")
    if args.max_cycles < 0:
        raise ValueError("--max-cycles must be >= 0")
    if args.include_related and not args.fetch_details:
        raise ValueError("--include-related requires --fetch-details")
    if args.delay_min < 0 or args.delay_max < 0 or args.delay_min > args.delay_max:
        raise ValueError("Delay values must be non-negative and delay-min <= delay-max")
    if not args.dry_run and not args.i_have_permission:
        raise ValueError("Refusing live storage without --i-have-permission. Get written permission/legal approval first.")
    if not re.match(r"^[A-Za-z0-9_]+$", args.mysql_table):
        raise ValueError("--mysql-table must contain only letters, numbers, and underscores")


def selected_source_urls(args: argparse.Namespace) -> list[str]:
    urls = list(args.source_url)
    if args.hanoi_haiphong:
        urls.extend([HANOI_URL, HAIPHONG_URL])
    if not urls:
        urls.append(LIST_URL)

    selected: list[str] = []
    seen: set[str] = set()
    for url in urls:
        absolute_url = canonical_url(url)
        ensure_supported_url(absolute_url)
        if absolute_url not in seen:
            seen.add(absolute_url)
            selected.append(absolute_url)
    return selected


def make_session(contact_email: str) -> requests.Session:
    session = requests.Session()
    contact = f" (+mailto:{quote(contact_email)})" if contact_email else ""
    session.headers.update(
        {
            "User-Agent": f"ComplianceHTMLCrawler/1.0{contact}",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "vi,en;q=0.8",
        }
    )
    return session


def collect_new_companies(
    args: argparse.Namespace,
    fetcher: Fetcher,
    companies: list[Company],
    existing_ids: set[str],
    in_run_ids: set[str],
    stats: CycleStats,
) -> list[Company]:
    pending = deque((company, True) for company in companies)
    queued_ids = {company.ma_so_thue for company in companies}
    collected: list[Company] = []

    while pending:
        company, may_expand_related = pending.popleft()
        stats.seen += 1
        if company.ma_so_thue in existing_ids or company.ma_so_thue in in_run_ids:
            logging.info("Duplicate skipped: %s %s", company.ma_so_thue, company.ten_doanh_nghiep)
            continue

        if args.fetch_details:
            try:
                fetcher.polite_sleep()
                logging.info("Fetching detail: %s", company.link_chi_tiet)
                detail_html = fetcher.get_html(company.link_chi_tiet)
                company = parse_detail(detail_html, company)
            except CrawlBlocked:
                raise
            except Exception as exc:
                stats.errors += 1
                logging.error("Detail failed; leaving for a later cycle: %s: %s", company.link_chi_tiet, exc)
                continue

            if args.include_related and may_expand_related:
                related = parse_related_companies(
                    detail_html,
                    source_page=company.source_page,
                    source_url=company.source_url,
                )
                for related_company in related:
                    tax_id = related_company.ma_so_thue
                    if tax_id in existing_ids or tax_id in in_run_ids or tax_id in queued_ids:
                        continue
                    queued_ids.add(tax_id)
                    pending.append((related_company, False))

        in_run_ids.add(company.ma_so_thue)
        collected.append(company)

    return collected


def store_companies(
    args: argparse.Namespace,
    csv_path: Path,
    mysql_conn,
    companies: list[Company],
    existing_ids: set[str],
    stats: CycleStats,
) -> None:
    if args.dry_run:
        for company in companies:
            logging.info(
                "DRY_RUN %s | %s | %s",
                company.ma_so_thue,
                company.ten_doanh_nghiep,
                company.link_chi_tiet,
            )
        stats.new += len(companies)
        return

    written = append_csv(csv_path, companies)
    if mysql_conn:
        upsert_mysql(mysql_conn, args.mysql_table, companies)
    existing_ids.update(company.ma_so_thue for company in companies)
    stats.new += written
    logging.info("Stored %s new companies", written)


def run_cycle(
    args: argparse.Namespace,
    fetcher: Fetcher,
    source_urls: list[str],
    csv_path: Path,
    existing_ids: set[str],
    mysql_conn,
) -> CycleStats:
    stats = CycleStats()
    source_queue = deque(SourceSpec(url=url, pages=args.pages, kind="main") for url in source_urls)
    queued_source_urls = set(source_urls)
    in_run_ids: set[str] = set()
    discovered_area_count = 0

    while source_queue:
        source = source_queue.popleft()
        stats.sources += 1
        logging.info(
            "Source %s kind=%s pages=%s: %s",
            stats.sources,
            source.kind,
            source.pages,
            source.url,
        )

        for page in range(1, source.pages + 1):
            url = build_list_url(source.url, page)
            try:
                logging.info("Fetching listing page %s: %s", page, url)
                html = fetcher.get_html(url)
            except CrawlBlocked:
                raise
            except Exception as exc:
                stats.errors += 1
                logging.error("Listing failed; continuing with next source: %s: %s", url, exc)
                break

            if args.discover_areas and source.kind == "main" and page == 1:
                area_urls = discover_area_urls(html, source.url)
                for area_url in area_urls:
                    if area_url in queued_source_urls:
                        continue
                    if args.max_area_sources and discovered_area_count >= args.max_area_sources:
                        break
                    queued_source_urls.add(area_url)
                    source_queue.append(SourceSpec(url=area_url, pages=args.area_pages, kind="area"))
                    discovered_area_count += 1
                stats.areas_discovered = discovered_area_count
                logging.info("Discovered locality sources so far: %s", discovered_area_count)

            companies = parse_listing(html, source_page=page, source_url=source.url)
            logging.info("Parsed %s companies from %s page %s", len(companies), source.kind, page)
            if not companies:
                break

            page_was_known = all(
                company.ma_so_thue in existing_ids or company.ma_so_thue in in_run_ids
                for company in companies
            )
            new_companies = collect_new_companies(
                args,
                fetcher,
                companies,
                existing_ids,
                in_run_ids,
                stats,
            )
            store_companies(args, csv_path, mysql_conn, new_companies, existing_ids, stats)

            if args.stop_when_page_known and page_was_known:
                logging.info("Stopping pagination for known newest-first source: %s", source.url)
                break

            if page < source.pages:
                fetcher.polite_sleep()

        if source_queue:
            fetcher.polite_sleep()

    return stats


def run() -> int:
    args = parse_args()
    setup_logging(Path(args.log_file), args.verbose)

    try:
        validate_args(args)
        source_urls = selected_source_urls(args)
        csv_path = Path(args.output)
        validate_csv_schema(csv_path)
    except Exception as exc:
        logging.error("%s", exc)
        return 2

    instance_lock = SingleInstanceLock(Path(args.lock_file))
    try:
        instance_lock.acquire()
    except Exception as exc:
        logging.error("%s", exc)
        return 5

    session = make_session(args.contact_email)
    user_agent = session.headers["User-Agent"]
    robots = RobotsGuard(user_agent=user_agent, timeout=args.timeout)
    fetcher = Fetcher(
        session=session,
        robots=robots,
        timeout=args.timeout,
        delay_min=args.delay_min,
        delay_max=args.delay_max,
        max_retries=args.max_retries,
    )

    try:
        cycle_number = 0
        while True:
            cycle_number += 1
            mysql_conn = None
            logging.info("Starting crawl cycle %s", cycle_number)

            try:
                robots.load()
                existing_ids = read_existing_tax_ids(csv_path)
                logging.info("Loaded %s existing tax IDs from %s", len(existing_ids), csv_path)

                if args.mysql_dsn and not args.dry_run:
                    mysql_conn = mysql_connection_from_dsn(args.mysql_dsn)
                    ensure_mysql_table(mysql_conn, args.mysql_table)

                stats = run_cycle(
                    args,
                    fetcher,
                    source_urls,
                    csv_path,
                    existing_ids,
                    mysql_conn,
                )
                logging.info(
                    "Cycle %s done. sources=%s areas=%s seen=%s new=%s errors=%s dry_run=%s",
                    cycle_number,
                    stats.sources,
                    stats.areas_discovered,
                    stats.seen,
                    stats.new,
                    stats.errors,
                    args.dry_run,
                )
            except CrawlBlocked as exc:
                logging.error("Crawl blocked by compliance guard: %s", exc)
                return 4
            except KeyboardInterrupt:
                logging.info("Stopped by user.")
                return 130
            except Exception as exc:
                logging.exception("Crawl cycle %s failed: %s", cycle_number, exc)
                if args.watch_minutes <= 0:
                    return 3
            finally:
                if mysql_conn:
                    mysql_conn.close()

            if args.watch_minutes <= 0:
                return 0
            if args.max_cycles and cycle_number >= args.max_cycles:
                logging.info("Reached --max-cycles=%s", args.max_cycles)
                return 0

            wait_seconds = args.watch_minutes * 60
            next_run = dt.datetime.now().astimezone() + dt.timedelta(seconds=wait_seconds)
            logging.info(
                "Waiting %.1f minutes. Next cycle at %s",
                args.watch_minutes,
                next_run.isoformat(timespec="seconds"),
            )
            try:
                time.sleep(wait_seconds)
            except KeyboardInterrupt:
                logging.info("Stopped by user while waiting.")
                return 130
    finally:
        instance_lock.release()


if __name__ == "__main__":
    raise SystemExit(run())
