
def recommend_options(feasible_options):
    """
    Rank feasible facility options using best-fit capacity.

    Smaller unused capacity is preferred.

    Recommendations are based only on facilities
    that have passed sport, capacity, timeslot,
    and equipment filtering.

    This function does not automatically select
    or book resources.
    """

    if not feasible_options:
        return []

    recommended = []

    for option in feasible_options:

        if not isinstance(option, dict):
            continue

        facility = option.get("facility")

        if not isinstance(facility, dict):
            continue

        capacity = facility.get("capacity")

        if (
            not isinstance(capacity, int)
            or isinstance(capacity, bool)
            or capacity <= 0
        ):
            continue

        recommended.append(option)

    recommended.sort(
        key=lambda option: (
            option["facility"]["capacity"],
            str(
                option["facility"].get("facility_name") or ""
            ).strip().lower()
        )
    )

    return recommended
