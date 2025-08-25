from os import listdir, sep
from os.path import isfile, exists
from pathlib import Path
from datetime import datetime
from tabulate import tabulate

import argparse
import sys
import os
import re


class FileNameClashError(Exception):
    def __init__(self, error: list[tuple[str, str]]):
        super().__init__(error)


def process_new_names(
    filtered_files: list[str],
    replacement_template: str,
    custom_regex: str | None,
    working_dir: Path,
) -> list[str]:
    new_file_names = [
        rename_file(
            name,
            replacement_template,
            i,
            len(filtered_files),
            working_dir,
            custom_regex,
        )
        for i, name in enumerate(filtered_files, start=1)
    ]

    # check in case there are any clashes in renaming all filtered files
    if len(set(new_file_names)) == len(filtered_files):
        return new_file_names

    # there is a clash
    # check the duplicate file name

    culprit_files: list[tuple[str, str]] = []

    for old_name, new_name in zip(filtered_files, new_file_names):
        if new_file_names.count(new_name) > 1:
            culprit_files.append((old_name, new_name))

    raise FileNameClashError(culprit_files)


def filter_files(file_names: list[str], custom_regex: str | None) -> list[str]:
    if not custom_regex:
        return file_names

    regex_compiled = re.compile(custom_regex)

    return [file for file in file_names if regex_compiled.match(file)]


def rename_file(
    file_name: str,
    replacement_template: str,
    index: int,
    selection_count: int,
    working_dir: Path,
    custom_regex: str | None = None,
) -> str:
    file = Path(f"{working_dir}{sep}{file_name}")
    stats = file.stat()
    absolute_path = file.absolute()

    creation_date = datetime.fromtimestamp(stats.st_birthtime)
    now = datetime.now()

    days = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]

    months = [
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ]

    name, ext = os.path.splitext(file.name)
    file_age = now - creation_date

    base_name = re.sub(r"[-_]", " ", name)

    variables: dict[str, str | int] = {
        "NAME": name,
        "EXT": ext,
        "EXTNAME": ext[1:],
        "FULLNAME": file.name,
        "ORIGINAL_NAME": file.name,
        "INDEX": index,
        "YYYY": creation_date.year,
        "MM": str(creation_date.month).zfill(2),
        "DD": str(creation_date.day).zfill(2),
        "HH": str(creation_date.hour).zfill(2),
        "mm": str(creation_date.minute).zfill(2),
        "ss": str(creation_date.second).zfill(2),
        "DAYNAME": days[creation_date.isoweekday() - 1],
        "MONTHNAME": months[creation_date.month - 1],
        "NOW": now.strftime(r"%Y%m%d_%H%M%S"),
        "AGE_DAYS": file_age.days,
        "SIZE": stats.st_size,
        "SIZE_KB": stats.st_size >> 10,
        "SIZE_MB": stats.st_size >> 20,
        "BASENAME": base_name,
        "UPPERCASE": name.upper(),
        "LOWERCASE": name.lower(),
        "TITLECASE": " ".join([word.capitalize() for word in base_name.split(" ")]),
        "PARENTDIR": absolute_path.parent.name,
        "ISODATE": creation_date.isoformat(),
        "TOTAL": selection_count
    }

    if custom_regex:
        regex = re.compile(custom_regex)
        match = regex.match(name)

        if match:
            for i, group in enumerate(match.groups(), start=1):
                variables[str(i)] = group

    def replacer(match: re.Match[str]):
        var = match.group(1)

        if var.startswith("ZINDEX"):
            pad_len = int(var.split(":")[1]) if ":" in var else 3
            return str(variables["INDEX"]).zfill(pad_len)

        return str(variables.get(var, match.group(0)))

    # regex matches $((multiple letters) ( (this is not a group) :(multiple numbers) ))
    return f"{re.sub(r'\$(\w+(?::\d+)?)', replacer, replacement_template)}{ext}"


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("path", help="The path you want to set as working directory.")
    parser.add_argument(
        "-p",
        "--preview",
        help="WILL NOT change the file names, just gives a preview.",
        action="store_true",
    )
    parser.add_argument(
        "-rt",
        "--replacement",
        "--replacement-template",
        help="The TEMPLATE which will be applied to all renamed files.",
    )
    parser.add_argument(
        "-r",
        "--regex",
        help="Enter custom RegEx to filter out files. Does NOT work for file extensions.",
    )

    print()

    args = parser.parse_args()

    if not args.path:
        sys.exit(
            "[ERROR] Please provide a working directory containing all files you want to rename."
        )

    if not exists(args.path):
        sys.exit(
            "[ERROR] Please enter a valid directory containing all files you want to rename."
        )

    working_dir = Path(args.path)

    file_names = [
        file for file in listdir(working_dir) if isfile(f"{working_dir}{sep}{file}")
    ]

    replacement_template = args.replacement

    if args.regex:
        regex = args.regex
    else:
        regex = None

    filtered_files = filter_files(file_names, regex)

    try:
        new_file_names = process_new_names(filtered_files, replacement_template, regex, working_dir)

    except FileNameClashError as error:
        culprit_files: list[tuple[str, str]] = error.args[0]

        print("The following files create a problem during the renaming process:")
        print(
            tabulate(
                culprit_files,
                tablefmt="rounded_grid",
                headers=["Old Name", "New Name (Clash)"],
            )
        )

    else:
        print(
            tabulate(
                [
                    [idx, old_name, new_name]
                    for idx, (old_name, new_name) in enumerate(
                        zip(filtered_files, new_file_names), start=1
                    )
                ],
                tablefmt="rounded_grid",
                headers=["Index", "Old Name", "New Name"],
            )
        )

        if not args.preview:
            for old_name, new_name in zip(filtered_files, new_file_names):
                os.rename(
                    f"{working_dir}{sep}{old_name}", f"{working_dir}{sep}{new_name}"
                )

            print("\n[CODE] Files renamed successfully.")

    print()


if __name__ == '__main__':
    main()