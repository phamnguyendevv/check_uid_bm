import argparse
import re
import sys


UID_WITH_INDEX_PATTERN = re.compile(r"^(\d+)\s+(\d+)$")
NUMBER_PATTERN = re.compile(r"\d+")


def parse_numbers(text: str) -> list[str]:
    return NUMBER_PATTERN.findall(text)


def write_lines(output_file: str, rows: list[str]) -> None:
    with open(output_file, "w", encoding="utf-8") as file:
        file.write("\n".join(rows))
        if rows:
            file.write("\n")


def detect_input_mode(input_file: str) -> str:
    with open(input_file, "r", encoding="utf-8") as file:
        return detect_input_mode_from_text(file.read())


def detect_input_mode_from_text(input_text: str) -> str:
    has_uid_with_index = False
    has_pipe_line = False

    for line in input_text.splitlines():
        text = line.strip()
        if not text:
            continue

        if UID_WITH_INDEX_PATTERN.match(text):
            has_uid_with_index = True
        elif "|" in text:
            has_pipe_line = True

    if has_uid_with_index:
        return "filter"
    if has_pipe_line:
        return "count-lines"
    return "count-lines"


def filter_uids(input_file: str, output_file: str, start: int | None, end: int | None) -> list[str]:
    with open(input_file, "r", encoding="utf-8") as file:
        result = filter_uids_from_text(file.read(), start, end)

    write_lines(output_file, result)
    return result


def filter_uids_from_text(input_text: str, start: int | None, end: int | None) -> list[str]:
    has_range = start is not None and end is not None

    if has_range:
        min_index = min(start, end)
        max_index = max(start, end)

    result: list[str] = []

    for line in input_text.splitlines():
        match = UID_WITH_INDEX_PATTERN.match(line.strip())
        if not match:
            continue

        uid = match.group(1)
        index = int(match.group(2))

        if not has_range or min_index <= index <= max_index:
            result.append(uid)

    return result


def count_uids_by_line(input_file: str, output_file: str) -> list[str]:
    with open(input_file, "r", encoding="utf-8") as file:
        result = count_uids_by_line_from_text(file.read())

    write_lines(output_file, result)
    return result


def count_uids_by_line_from_text(input_text: str) -> list[str]:
    rows: list[tuple[str, int]] = []

    for line in input_text.splitlines():
        text = line.strip()
        if not text:
            continue

        uids = [uid.strip() for uid in text.split("|") if uid.strip()]
        if not uids:
            continue

        rows.append((uids[0], len(uids)))

    rows.sort(key=lambda row: row[1])
    return [f"{uid} - {count}" for uid, count in rows]


def filter_excluded_numbers(input_file: str, output_file: str, excluded_text: str) -> list[str]:
    with open(input_file, "r", encoding="utf-8") as file:
        result = filter_excluded_numbers_from_text(file.read(), excluded_text)

    write_lines(output_file, result)
    return result


def filter_excluded_numbers_from_text(input_text: str, excluded_text: str) -> list[str]:
    excluded_numbers = set(parse_numbers(excluded_text))
    input_numbers = parse_numbers(input_text)
    return [number for number in input_numbers if number not in excluded_numbers]


def count_users_by_bm_from_text(input_text: str, bm_text: str) -> list[str]:
    target_bms = list(dict.fromkeys(parse_numbers(bm_text)))
    if not target_bms:
        return []

    rows: list[tuple[str, str]] = []
    all_users: list[str] = []
    seen_users: set[str] = set()

    for line in input_text.splitlines():
        numbers = parse_numbers(line)
        if len(numbers) < 2:
            continue

        user_id = numbers[0]
        bm_id = numbers[1]
        rows.append((user_id, bm_id))

        if user_id not in seen_users:
            all_users.append(user_id)
            seen_users.add(user_id)

    result: list[str] = []

    for target_bm in target_bms:
        matched_user_set = {user_id for user_id, bm_id in rows if bm_id == target_bm}
        matched_users = [user_id for user_id in all_users if user_id in matched_user_set]

        if len(target_bms) > 1:
            result.append(f"BM {target_bm}")

        result.append(str(len(matched_user_set)))
        result.append("--------")
        result.extend(matched_users)

        if len(target_bms) > 1:
            result.append("")

    if result and result[-1] == "":
        result.pop()

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Loc UID tu file text.")
    parser.add_argument("-i", "--input", default="input.txt", help="File input, mac dinh la input.txt")
    parser.add_argument("-o", "--output", default="output.txt", help="File output, mac dinh la output.txt")
    parser.add_argument("--from-index", type=int, dest="from_index", help="So thu tu bat dau")
    parser.add_argument("--to-index", type=int, dest="to_index", help="So thu tu ket thuc")
    parser.add_argument(
        "--count-lines",
        action="store_true",
        help="Dem so UID tren moi dong ngan cach bang dau | va tra ve UID dau tien - so luong",
    )

    args = parser.parse_args()

    if args.count_lines:
        uids = count_uids_by_line(args.input, args.output)
    elif args.from_index is not None or args.to_index is not None:
        uids = filter_uids(args.input, args.output, args.from_index, args.to_index)
    elif detect_input_mode(args.input) == "count-lines":
        print("Tu dong nhan dang input dang UID ngan cach bang |, chay che do --count-lines.", file=sys.stderr)
        uids = count_uids_by_line(args.input, args.output)
    else:
        uids = filter_uids(args.input, args.output, args.from_index, args.to_index)

    if not uids:
        print("Khong tim thay UID phu hop. Hay kiem tra lai dinh dang input.", file=sys.stderr)

    for uid in uids:
        print(uid)


if __name__ == "__main__":
    main()
