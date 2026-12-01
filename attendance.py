"""Validate one class roster and summarize its attendance."""
import csv
import io


def summarize(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    fields = reader.fieldnames or []
    required = {"student_id", "name", "classes_held", "classes_attended"}
    missing = required.difference(fields)
    if missing:
        raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
    if len(fields) != len(set(fields)):
        raise ValueError("Duplicate column name")

    ids = set()
    percentages = []
    below = []
    for row in reader:
        if None in row or any(not (row[key] or "").strip() for key in required):
            raise ValueError(f"Invalid field count or empty value at line {reader.line_num}")
        student = row["student_id"].strip()
        if student in ids:
            raise ValueError(f"Repeated student ID at line {reader.line_num}")
        ids.add(student)
        try:
            held = int(row["classes_held"])
            attended = int(row["classes_attended"])
        except ValueError:
            raise ValueError(f"Expected integer counts at line {reader.line_num}") from None
        if held <= 0 or not 0 <= attended <= held:
            raise ValueError(f"Invalid class counts at line {reader.line_num}")
        percent = 100 * attended / held
        percentages.append(percent)
        if 4 * attended < 3 * held:
            below.append(dict(student_id=student, name=row["name"].strip(),
                              attendance_percentage=round(percent, 2)))
    if not percentages:
        raise ValueError("No student records")
    return dict(number_of_students=len(ids),
                average_attendance_percentage=round(sum(percentages) / len(ids), 2),
                students_below_75=below)
