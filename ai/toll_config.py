"""
Toll booth business rules - shared by evaluation, integration and SCADA.

Vehicle class (AI output)  ->  toll category  ->  fee  ->  lane
"""

SHORT_NAME = {
    "Big Truck": "Big Truck",
    "City Car": "City Car",
    "Multi Purpose Vehicle": "MPV",
    "Sedan": "Sedan",
    "Sport Utility Vehicle": "SUV",
    "Truck": "Truck",
    "Van": "Van",
}

# toll category number for every vehicle class
CATEGORY = {
    "City Car": 1,
    "Sedan": 1,
    "Sport Utility Vehicle": 2,
    "Multi Purpose Vehicle": 2,
    "Van": 3,
    "Truck": 4,
    "Big Truck": 5,
}

CATEGORY_NAME = {
    1: "Cat 1 - Car",
    2: "Cat 2 - Large car",
    3: "Cat 3 - Light commercial",
    4: "Cat 4 - Truck",
    5: "Cat 5 - Heavy truck",
}

FEE_EUR = {1: 2.0, 2: 3.0, 3: 5.0, 4: 8.0, 5: 12.0}

HEAVY_CATEGORIES = {4, 5}          # these vehicles go to the heavy-vehicle lane


def fee_for_class(class_name):
    return FEE_EUR[CATEGORY[class_name]]


def lane_for_class(class_name):
    return "HEAVY" if CATEGORY[class_name] in HEAVY_CATEGORIES else "NORMAL"