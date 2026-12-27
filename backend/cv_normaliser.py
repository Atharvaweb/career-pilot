import re


def extract_name(text: str) -> str | None:
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    if not lines:
        return None

    candidate = lines[0]

    if candidate.casefold() in {
        "curriculum vitae", "resume", "cv"
    }:
        return None

    if 2 <= len(candidate.split()) <= 5:
        if all(
            char.isalpha() or char in " .-'"
            for char in candidate
        ):
            return candidate

    return None


def normalise_location(location: str | None) -> str | None:
    if not location:
        return None

    return location.split("|")[0].strip()


def normalise_skills(skills: list[str]) -> list[str]:
    cleaned = []
    seen = set()

    for group in skills:
        if ":" in group:
            group = group.split(":", 1)[1]

        group = re.sub(r"[()]", ",", group)

        for skill in group.split(","):
            skill = skill.strip()
            key = skill.casefold()

            if skill and key not in seen:
                cleaned.append(skill)
                seen.add(key)

    return cleaned


def extract_grade(text: str, degree: str) -> str | None:
    if not degree.strip():
        return None

    for line in text.splitlines():
        if degree.casefold() not in line.casefold():
            continue

        match = re.search(
            r"\b(?:High Commendation|Distinction|Merit|Pass)\b"
            r"|CGPA\s*:?\s*\d+(?:\.\d+)?\s*/\s*\d+",
            line,
            re.IGNORECASE,
        )

        if match:
            return match.group()

    return None