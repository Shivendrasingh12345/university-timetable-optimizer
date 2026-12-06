"""
Generates standardized Small, Medium, and Large benchmark datasets under data/
and validates internal consistency & feasibility using DataLoader.validate_dataset().
"""

import argparse
import csv
import random
import shutil
from pathlib import Path
from backend.app.database.data_loader import DataLoader


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def write_csv(path: Path, fieldnames: list[str], rows: list[list]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(fieldnames)
        writer.writerows(rows)


def build_small_dataset():
    small_dir = DATA_DIR / "small"
    small_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("cohorts.csv", "courses.csv", "faculty.csv", "rooms.csv", "timeslots.csv"):
        shutil.copy2(DATA_DIR / fname, small_dir / fname)


def build_medium_dataset():
    med_dir = DATA_DIR / "medium"
    cohorts = [
        ["CSE-1A", "Computer Science Year 1 Section A", 60, "Computer Science"],
        ["CSE-1B", "Computer Science Year 1 Section B", 55, "Computer Science"],
        ["CSE-2A", "Computer Science Year 2 Section A", 60, "Computer Science"],
        ["CSE-2B", "Computer Science Year 2 Section B", 50, "Computer Science"],
        ["IT-1A", "Information Technology Year 1 A", 55, "Information Technology"],
        ["ECE-1A", "Electronics Year 1 Section A", 50, "Electronics Engineering"],
        ["ECE-2A", "Electronics Year 2 Section A", 45, "Electronics Engineering"],
        ["ME-1A", "Mechanical Year 1 Section A", 45, "Mechanical Engineering"],
    ]

    rooms = [
        ["R101", "Lecture Hall 101", 70, "false", "Science Block"],
        ["R102", "Lecture Hall 102", 65, "false", "Science Block"],
        ["R103", "Lecture Hall 103", 60, "false", "Science Block"],
        ["R201", "Classroom 201", 60, "false", "Engineering Wing"],
        ["R202", "Classroom 202", 55, "false", "Engineering Wing"],
        ["R203", "Classroom 203", 50, "false", "Engineering Wing"],
        ["R204", "Classroom 204", 50, "false", "Engineering Wing"],
        ["LAB301", "Computing Lab 1", 65, "true", "Technology Tower"],
        ["LAB302", "Computing Lab 2", 60, "true", "Technology Tower"],
        ["LAB303", "Electronics & Mech Lab", 55, "true", "Engineering Wing"],
    ]

    faculty = [
        ["F01", "Dr. Alan Turing", "Computer Science", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F02", "Prof. Ada Lovelace", "Computer Science", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F03", "Dr. Grace Hopper", "Computer Science", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F04", "Prof. John von Neumann", "Computer Science", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F05", "Dr. Donald Knuth", "Computer Science", 12, "Mon;Tue;Wed;Thu"],
        ["F06", "Prof. Tim Berners-Lee", "Information Technology", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F07", "Dr. Barbara Liskov", "Information Technology", 12, "Tue;Wed;Thu;Fri"],
        ["F08", "Dr. Claude Shannon", "Electronics Engineering", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F09", "Prof. Nikola Tesla", "Electronics Engineering", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F10", "Dr. James Watt", "Mechanical Engineering", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F11", "Prof. Emmy Noether", "Mathematics", 14, "Mon;Tue;Wed;Thu;Fri"],
        ["F12", "Dr. Edsger Dijkstra", "Computer Science", 12, "Mon;Wed;Fri;Tue"],
    ]

    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    periods = [
        ("09:00", "10:00"),
        ("10:00", "11:00"),
        ("11:15", "12:15"),
        ("13:15", "14:15"),
        ("14:15", "15:15"),
        ("15:30", "16:30"),
    ]
    timeslots = []
    idx = 0
    for d in days:
        for p_idx, (st, en) in enumerate(periods, start=1):
            timeslots.append([f"{d.upper()}_{p_idx}", d, st, en, idx])
            idx += 1

    courses = [
        ["CS101", "Programming Fundamentals", "CSE-1A", "F01", 3, "false"],
        ["CS101L", "Programming Lab", "CSE-1A", "F01", 2, "true"],
        ["MA101", "Linear Algebra", "CSE-1A", "F11", 3, "false"],
        ["CS102", "Digital Logic", "CSE-1A", "F04", 3, "false"],

        ["CS101-B", "Programming Fundamentals", "CSE-1B", "F02", 3, "false"],
        ["CS101L-B", "Programming Lab", "CSE-1B", "F02", 2, "true"],
        ["MA101-B", "Linear Algebra", "CSE-1B", "F11", 3, "false"],
        ["CS102-B", "Digital Logic", "CSE-1B", "F04", 3, "false"],

        ["CS201", "Data Structures & Algorithms", "CSE-2A", "F03", 3, "false"],
        ["CS201L", "DSA Lab", "CSE-2A", "F03", 2, "true"],
        ["CS202", "Database Systems", "CSE-2A", "F05", 3, "false"],
        ["CS203", "Operating Systems", "CSE-2A", "F12", 3, "false"],

        ["CS201-B", "Data Structures & Algorithms", "CSE-2B", "F03", 3, "false"],
        ["CS201L-B", "DSA Lab", "CSE-2B", "F01", 2, "true"],
        ["CS202-B", "Database Systems", "CSE-2B", "F05", 3, "false"],
        ["CS203-B", "Operating Systems", "CSE-2B", "F12", 3, "false"],

        ["IT101", "Web Engineering", "IT-1A", "F06", 3, "false"],
        ["IT101L", "Web Engineering Lab", "IT-1A", "F06", 2, "true"],
        ["IT102", "Computer Networks", "IT-1A", "F07", 3, "false"],
        ["IT103", "Discrete Structures", "IT-1A", "F11", 3, "false"],

        ["EC101", "Signals & Systems", "ECE-1A", "F08", 3, "false"],
        ["EC102", "Electronic Devices", "ECE-1A", "F09", 3, "false"],
        ["EC102L", "Devices Lab", "ECE-1A", "F09", 2, "true"],
        ["EC103", "Probability & Random Vars", "ECE-1A", "F07", 3, "false"],

        ["EC201", "Digital Signal Processing", "ECE-2A", "F08", 3, "false"],
        ["EC202", "Control Systems", "ECE-2A", "F09", 3, "false"],
        ["EC202L", "DSP Lab", "ECE-2A", "F08", 2, "true"],
        ["EC203", "Microprocessors", "ECE-2A", "F04", 3, "false"],

        ["ME101", "Engineering Mechanics", "ME-1A", "F10", 3, "false"],
        ["ME102", "Thermodynamics", "ME-1A", "F10", 3, "false"],
        ["ME102L", "Thermal Lab", "ME-1A", "F10", 2, "true"],
        ["ME103", "CAD & Manufacturing", "ME-1A", "F06", 3, "false"],
    ]

    write_csv(med_dir / "cohorts.csv", ["cohort_id", "cohort_name", "size", "department"], cohorts)
    write_csv(med_dir / "rooms.csv", ["room_id", "room_name", "capacity", "is_lab", "building"], rooms)
    write_csv(med_dir / "faculty.csv", ["faculty_id", "name", "department", "max_hours_per_week", "available_days"], faculty)
    write_csv(med_dir / "timeslots.csv", ["timeslot_id", "day", "start_time", "end_time", "slot_index"], timeslots)
    write_csv(med_dir / "courses.csv", ["course_id", "course_name", "cohort_id", "faculty_id", "credits", "requires_lab"], courses)


def build_large_dataset():
    large_dir = DATA_DIR / "large"
    cohorts = [
        ["CSE-1A", "CSE Year 1 A", 65, "Computer Science"],
        ["CSE-1B", "CSE Year 1 B", 60, "Computer Science"],
        ["CSE-2A", "CSE Year 2 A", 60, "Computer Science"],
        ["CSE-2B", "CSE Year 2 B", 55, "Computer Science"],
        ["CSE-3A", "CSE Year 3 A", 55, "Computer Science"],
        ["AI-1A", "AI & DS Year 1 A", 60, "Artificial Intelligence"],
        ["AI-2A", "AI & DS Year 2 A", 55, "Artificial Intelligence"],
        ["IT-1A", "IT Year 1 A", 55, "Information Technology"],
        ["IT-2A", "IT Year 2 A", 50, "Information Technology"],
        ["ECE-1A", "ECE Year 1 A", 50, "Electronics Engineering"],
        ["ECE-2A", "ECE Year 2 A", 50, "Electronics Engineering"],
        ["ECE-3A", "ECE Year 3 A", 45, "Electronics Engineering"],
        ["ME-1A", "Mechanical Year 1 A", 50, "Mechanical Engineering"],
        ["ME-2A", "Mechanical Year 2 A", 45, "Mechanical Engineering"],
        ["CE-1A", "Civil Year 1 A", 45, "Civil Engineering"],
    ]

    rooms = [
        ["LH101", "Lecture Hall 101", 80, "false", "Main Block"],
        ["LH102", "Lecture Hall 102", 75, "false", "Main Block"],
        ["LH103", "Lecture Hall 103", 70, "false", "Main Block"],
        ["LH104", "Lecture Hall 104", 65, "false", "Main Block"],
        ["CR201", "Classroom 201", 65, "false", "Academic Wing"],
        ["CR202", "Classroom 202", 60, "false", "Academic Wing"],
        ["CR203", "Classroom 203", 60, "false", "Academic Wing"],
        ["CR204", "Classroom 204", 55, "false", "Academic Wing"],
        ["CR205", "Classroom 205", 55, "false", "Academic Wing"],
        ["CR206", "Classroom 206", 50, "false", "Academic Wing"],
        ["CR207", "Classroom 207", 50, "false", "Academic Wing"],
        ["CR208", "Classroom 208", 50, "false", "Academic Wing"],
        ["LAB301", "Computing Lab 1", 70, "true", "Tech Tower"],
        ["LAB302", "Computing Lab 2", 65, "true", "Tech Tower"],
        ["LAB303", "AI & ML Lab 3", 60, "true", "Tech Tower"],
        ["LAB304", "Networks & IT Lab 4", 55, "true", "Tech Tower"],
        ["LAB401", "Electronics Lab 1", 55, "true", "Engineering Block"],
        ["LAB402", "Mechanical & Civil Lab", 55, "true", "Engineering Block"],
    ]

    faculty = [
        ["F01", "Dr. Alan Turing", "Computer Science", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F02", "Prof. Ada Lovelace", "Computer Science", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F03", "Dr. Grace Hopper", "Computer Science", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F04", "Prof. John von Neumann", "Computer Science", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F05", "Dr. Donald Knuth", "Computer Science", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F06", "Dr. Edsger Dijkstra", "Computer Science", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F07", "Prof. Geoffrey Hinton", "Artificial Intelligence", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F08", "Dr. Yann LeCun", "Artificial Intelligence", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F09", "Prof. Tim Berners-Lee", "Information Technology", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F10", "Dr. Barbara Liskov", "Information Technology", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F11", "Dr. Claude Shannon", "Electronics Engineering", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F12", "Prof. Nikola Tesla", "Electronics Engineering", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F13", "Dr. Gordon Moore", "Electronics Engineering", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F14", "Dr. James Watt", "Mechanical Engineering", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F15", "Prof. Osborne Reynolds", "Mechanical Engineering", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F16", "Dr. Karl Terzaghi", "Civil Engineering", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F17", "Prof. Emmy Noether", "Mathematics", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F18", "Dr. Leonhard Euler", "Mathematics", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F19", "Prof. Leslie Lamport", "Computer Science", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F20", "Dr. Andrew Ng", "Artificial Intelligence", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F21", "Prof. Vint Cerf", "Information Technology", 16, "Mon;Tue;Wed;Thu;Fri"],
        ["F22", "Dr. Richard Feynman", "Physics", 16, "Mon;Tue;Wed;Thu;Fri"],
    ]

    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    periods = [
        ("08:30", "09:30"),
        ("09:30", "10:30"),
        ("10:45", "11:45"),
        ("11:45", "12:45"),
        ("13:45", "14:45"),
        ("14:45", "15:45"),
        ("15:45", "16:45"),
    ]
    timeslots = []
    idx = 0
    for d in days:
        for p_idx, (st, en) in enumerate(periods, start=1):
            timeslots.append([f"{d.upper()}_{p_idx}", d, st, en, idx])
            idx += 1

    # 60 courses across 15 cohorts (4 courses per cohort = 165 sessions), max 9 credits per faculty
    courses = [
        # CSE-1A
        ["CSE101A", "Programming in Python", "CSE-1A", "F01", 3, "false"],
        ["CSE101LA", "Python Lab", "CSE-1A", "F01", 2, "true"],
        ["MAT101A", "Calculus & Linear Algebra", "CSE-1A", "F17", 3, "false"],
        ["PHY101A", "Engineering Physics", "CSE-1A", "F22", 3, "false"],
        # CSE-1B
        ["CSE101B", "Programming in Python", "CSE-1B", "F02", 3, "false"],
        ["CSE101LB", "Python Lab", "CSE-1B", "F02", 2, "true"],
        ["MAT101B", "Calculus & Linear Algebra", "CSE-1B", "F17", 3, "false"],
        ["PHY101B", "Engineering Physics", "CSE-1B", "F22", 3, "false"],
        # CSE-2A
        ["CSE201A", "Data Structures", "CSE-2A", "F03", 3, "false"],
        ["CSE201LA", "Data Structures Lab", "CSE-2A", "F03", 2, "true"],
        ["CSE202A", "Database Systems", "CSE-2A", "F04", 3, "false"],
        ["MAT201A", "Discrete Math", "CSE-2A", "F18", 3, "false"],
        # CSE-2B
        ["CSE201B", "Data Structures", "CSE-2B", "F05", 3, "false"],
        ["CSE201LB", "Data Structures Lab", "CSE-2B", "F05", 2, "true"],
        ["CSE202B", "Database Systems", "CSE-2B", "F04", 3, "false"],
        ["MAT201B", "Discrete Math", "CSE-2B", "F18", 3, "false"],
        # CSE-3A
        ["CSE301A", "Operating Systems", "CSE-3A", "F06", 3, "false"],
        ["CSE302A", "Distributed Systems", "CSE-3A", "F19", 3, "false"],
        ["CSE302LA", "Systems Lab", "CSE-3A", "F06", 2, "true"],
        ["CSE303A", "Compiler Design", "CSE-3A", "F19", 3, "false"],
        # AI-1A
        ["AI101A", "Foundations of AI", "AI-1A", "F07", 3, "false"],
        ["AI101LA", "AI Programming Lab", "AI-1A", "F07", 2, "true"],
        ["MAT102A", "Probability & Statistics", "AI-1A", "F17", 3, "false"],
        ["AI102A", "Data Wrangling", "AI-1A", "F20", 3, "false"],
        # AI-2A
        ["AI201A", "Machine Learning", "AI-2A", "F20", 3, "false"],
        ["AI201LA", "ML Studio Lab", "AI-2A", "F08", 2, "true"],
        ["AI202A", "Deep Learning", "AI-2A", "F08", 3, "false"],
        ["AI203A", "Optimization Methods", "AI-2A", "F18", 3, "false"],
        # IT-1A
        ["IT101A", "Web Technologies", "IT-1A", "F09", 3, "false"],
        ["IT101LA", "Web Dev Lab", "IT-1A", "F09", 2, "true"],
        ["IT102A", "Software Engineering", "IT-1A", "F10", 3, "false"],
        ["IT103A", "Computer Organization", "IT-1A", "F03", 3, "false"],
        # IT-2A
        ["IT201A", "Computer Networks", "IT-2A", "F21", 3, "false"],
        ["IT201LA", "Networking Lab", "IT-2A", "F21", 2, "true"],
        ["IT202A", "Cloud Computing", "IT-2A", "F10", 3, "false"],
        ["IT203A", "Information Security", "IT-2A", "F06", 3, "false"],
        # ECE-1A
        ["ECE101A", "Circuit Analysis", "ECE-1A", "F11", 3, "false"],
        ["ECE101LA", "Circuits Lab", "ECE-1A", "F11", 2, "true"],
        ["ECE102A", "Electromagnetics", "ECE-1A", "F12", 3, "false"],
        ["PHY102A", "Semiconductor Physics", "ECE-1A", "F22", 3, "false"],
        # ECE-2A
        ["ECE201A", "Signals & Systems", "ECE-2A", "F11", 3, "false"],
        ["ECE202A", "Analog Electronics", "ECE-2A", "F13", 3, "false"],
        ["ECE202LA", "Analog Lab", "ECE-2A", "F13", 2, "true"],
        ["ECE203A", "Digital Electronics", "ECE-2A", "F12", 3, "false"],
        # ECE-3A
        ["ECE301A", "VLSI Design", "ECE-3A", "F13", 3, "false"],
        ["ECE302A", "Communication Systems", "ECE-3A", "F12", 3, "false"],
        ["ECE302LA", "Communication Lab", "ECE-3A", "F21", 2, "true"],
        ["ECE303A", "Embedded Systems", "ECE-3A", "F19", 3, "false"],
        # ME-1A
        ["ME101A", "Engineering Mechanics", "ME-1A", "F14", 3, "false"],
        ["ME102A", "Thermodynamics", "ME-1A", "F15", 3, "false"],
        ["ME102LA", "Thermal Lab", "ME-1A", "F14", 2, "true"],
        ["ME103A", "Material Science", "ME-1A", "F05", 3, "false"],
        # ME-2A
        ["ME201A", "Fluid Mechanics", "ME-2A", "F15", 3, "false"],
        ["ME202A", "Machine Design", "ME-2A", "F14", 3, "false"],
        ["ME202LA", "Fluid & CAD Lab", "ME-2A", "F15", 2, "true"],
        ["ME203A", "Manufacturing Tech", "ME-2A", "F09", 3, "false"],
        # CE-1A
        ["CE101A", "Structural Analysis", "CE-1A", "F16", 3, "false"],
        ["CE102A", "Geotechnical Engineering", "CE-1A", "F16", 3, "false"],
        ["CE102LA", "Materials & Survey Lab", "CE-1A", "F16", 2, "true"],
        ["CE103A", "Fluid Hydraulics", "CE-1A", "F02", 3, "false"],
    ]

    write_csv(large_dir / "cohorts.csv", ["cohort_id", "cohort_name", "size", "department"], cohorts)
    write_csv(large_dir / "rooms.csv", ["room_id", "room_name", "capacity", "is_lab", "building"], rooms)
    write_csv(large_dir / "faculty.csv", ["faculty_id", "name", "department", "max_hours_per_week", "available_days"], faculty)
    write_csv(large_dir / "timeslots.csv", ["timeslot_id", "day", "start_time", "end_time", "slot_index"], timeslots)
    write_csv(large_dir / "courses.csv", ["course_id", "course_name", "cohort_id", "faculty_id", "credits", "requires_lab"], courses)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate deterministic Small, Medium, and Large benchmark datasets."
    )
    parser.add_argument(
        "--dataset",
        default="all",
        choices=["all", "small", "medium", "large"],
        help="Benchmark dataset size to generate (default: all).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Fixed random seed for deterministic execution contract (default: 42).",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    random.seed(args.seed)

    builders = {
        "small": build_small_dataset,
        "medium": build_medium_dataset,
        "large": build_large_dataset,
    }
    targets = ("small", "medium", "large") if args.dataset == "all" else (args.dataset,)

    for name in targets:
        builders[name]()
        loader = DataLoader(dataset_name=name)
        ds = loader.load_dataset()
        errs = loader.validate_dataset(ds)
        sessions = sum(c.credits for c in ds.courses.values())
        print(
            f"[{name}] seed={args.seed}, courses={len(ds.courses)}, sessions={sessions}, "
            f"cohorts={len(ds.cohorts)}, rooms={len(ds.rooms)}, faculty={len(ds.faculty)}, "
            f"slots={len(ds.timeslots)}, errors={errs}"
        )
        assert not errs, f"Dataset {name} failed validation: {errs}"


if __name__ == "__main__":
    main()
