"""Synthetic hospital directory for ClaimShield-A demonstrations.

All records are fictional and do not represent real insurer or hospital
network affiliations.
"""

_HOSPITALS = [
    {
        "hospital_id": "HOSP-BLR-001",
        "name": "Demo City Multispeciality Hospital",
        "city": "Bengaluru",
        "state": "Karnataka",
        "specialities": "General Medicine, Cardiology, Orthopaedics, Neurology",
        "network_status": "IN_NETWORK",
    },
    {
        "hospital_id": "HOSP-BLR-002",
        "name": "Green Valley Medical Centre",
        "city": "Bengaluru",
        "state": "Karnataka",
        "specialities": "General Medicine, Paediatrics, Gynaecology",
        "network_status": "IN_NETWORK",
    },
    {
        "hospital_id": "HOSP-BLR-003",
        "name": "Metro Heart and Trauma Institute",
        "city": "Bengaluru",
        "state": "Karnataka",
        "specialities": "Cardiology, Cardiac Surgery, Emergency Care",
        "network_status": "OUT_OF_NETWORK",
    },
    {
        "hospital_id": "HOSP-MYS-001",
        "name": "Mysuru Demonstration Hospital",
        "city": "Mysuru",
        "state": "Karnataka",
        "specialities": "General Medicine, Surgery, Orthopaedics",
        "network_status": "IN_NETWORK",
    },
    {
        "hospital_id": "HOSP-HYD-001",
        "name": "Deccan Sample Medical Institute",
        "city": "Hyderabad",
        "state": "Telangana",
        "specialities": "Oncology, Neurology, General Medicine",
        "network_status": "OUT_OF_NETWORK",
    },
    {
        "hospital_id": "HOSP-MUM-001",
        "name": "Western India Demo Hospital",
        "city": "Mumbai",
        "state": "Maharashtra",
        "specialities": "Cardiology, Oncology, Emergency Care",
        "network_status": "IN_NETWORK",
    },
]


def get_all_hospitals():
    """Return copies of all synthetic hospital records."""
    return [hospital.copy() for hospital in _HOSPITALS]


def get_hospital(hospital_id):
    """Return one synthetic hospital by ID, or None if it does not exist."""
    for hospital in _HOSPITALS:
        if hospital["hospital_id"] == hospital_id:
            return hospital.copy()
    return None


def search_hospitals(city="", keyword="", network_only=False):
    """Search synthetic hospitals by city/name/speciality and network status."""
    city_term = str(city or "").strip().casefold()
    keyword_term = str(keyword or "").strip().casefold()

    matches = []
    for hospital in _HOSPITALS:
        if city_term and city_term not in hospital["city"].casefold():
            continue

        searchable = " ".join(
            (
                hospital["name"],
                hospital["city"],
                hospital["state"],
                hospital["specialities"],
                hospital["hospital_id"],
            )
        ).casefold()

        if keyword_term and keyword_term not in searchable:
            continue

        if network_only and hospital["network_status"] != "IN_NETWORK":
            continue

        matches.append(hospital.copy())

    return matches
