
from src.database.connection import database_session
from src.utils.logger import get_logger


logger = get_logger(__name__)


CATEGORY_MAPPING = {
    "transmission": {
        "automatic": [
            "Automatik",
            "Automatic",
            "Automatic_Transmission",
            "Automaat",
            "Automatique",
            "Automático",
            "Automatico"
        ],
        "manual": [
            "Schaltgetriebe",
            "Manual",
            "Manual_Gearbox",
            "Handgeschakeld",
            "Boîte manuelle",
            "Manuale"
        ],
        "semi_automatic": [
            "Halbautomatik",
            "Semi_Automatic",
            "Half/Semi-automaat",
            "Semi-automatic"
        ]
    },

    "fuel": {
        "petrol": [
            "Benzin",
            "Petrol",
            "Gasoline",
            "Benzine",
            "Essence",
            "Benzina",
            "Gasolina"
        ],
        "diesel": [
            "Diesel",
            "Gasóleo",
            "Gasoil"
        ],
        "electric": [
            "Elektro",
            "Electric",
            "Elektrisch",
            "Électrique",
            "Elettrica",
            "Eléctrico"
        ],
        "hybrid": [
            "Hybrid",
            "Hybride",
            "Ibrida",
            "Híbrido"
        ],
        "lpg": [
            "LPG",
            "Autogas",
            "GPL"
        ],
        "cng": [
            "CNG",
            "Erdgas",
            "Metano"
        ],
        "hydrogen": [
            "Hydrogen",
            "Wasserstoff"
        ],
        "hybrid_petrol": [
            "mhev-petrol",
            "phev-petrol",
            "hev-petrol"
        ],

        "hybrid_diesel": [
            "mhev-diesel",
            "phev-diesel",
            "hev-diesel"
        ],

        "cng": [
            "cng-petrol"
        ],

        "ethanol": [
            "ethanol-petrol"
        ],

        "unknown": [
            "h"
        ]
    },

    "body_type": {
        "sedan": [
            "Sedan",
            "Limousine",
            "Berline",
            "Berlina"
        ],
        "hatchback": [
            "Hatchback"
        ],
        "station_wagon": [
            "Kombi",
            "Station wagon",
            "Stationwagen",
            "Break",
            "Familiare"
        ],
        "suv": [
            "SUV"
        ],
        "coupe": [
            "Coupé",
            "Coupe",
            "CoupÃ©"
        ],
        "convertible": [
            "Cabrio",
            "Convertible",
            "Cabriolet"
        ],
        "van": [
            "Van",
            "Minivan",
            "Monovolume"
        ],
        "pickup": [
            "Pickup",
            "Pick-up"
        ]
    },

    "color": {
        "black": [
            "Schwarz",
            "Black",
            "Zwart",
            "Noir",
            "Nero",
            "Negro"
        ],
        "white": [
            "Weiß",
            "Weiss",
            "WeiÃŸ",
            "White",
            "Wit",
            "Blanc",
            "Bianco",
            "Blanco"
        ],
        "grey": [
            "Grau",
            "Grey",
            "Gray",
            "Grijs",
            "Gris",
            "Grigio"
        ],
        "silver": [
            "Silber",
            "Silver",
            "Zilver",
            "Argent",
            "Argento",
            "Plata"
        ],
        "blue": [
            "Blau",
            "Blue",
            "Blauw",
            "Bleu",
            "Blu",
            "Azul"
        ],
        "red": [
            "Rot",
            "Red",
            "Rood",
            "Rouge",
            "Rosso",
            "Rojo"
        ],
        "green": [
            "Grün",
            "Green",
            "Groen",
            "Vert",
            "Verde"
        ],
        "brown": [
            "Braun",
            "Brown",
            "Bruin",
            "Marron",
            "Marrone"
        ],
        "yellow": [
            "Gelb",
            "Yellow",
            "Geel",
            "Jaune",
            "Giallo",
            "Amarillo"
        ]
    }
}


ADDITIONAL_MAPPING = {
    "fuel": {
        "petrol": [
            "normal/benzin 91",
            "super 95",
            "super e10 95",
            "normal/benzin e10 91",
            "benzin, e10-geeignet",
            "super plus 98",
            "super plus e10 98",
            "benzina 91"
        ],
        "electric": [
            "strom"
        ],
        "hybrid_petrol": [
            "elektro/benzin",
            "electro/gasolina",
            "elektro/benzine",
            "hybrid (benzin/elektro)",
            "hybrid (benzin/elektro), plug-in-hybrid",
            "hybrid (benzin/elektro), e10-geeignet, plug-in-hybrid",
            "hybrid (benzin/elektro), e10-geeignet",
            "hybrid elektro/benzin",
            "hybride elektrisch/benzine",
            "mild-hybrid benzin/elektro",
            "voll-hybrid benzin/elektro"
        ],
        "hybrid_diesel": [
            "elektro/diesel",
            "electro/diésel",
            "hybrid (diesel/elektro)",
            "hybrid (diesel/elektro), plug-in-hybrid",
            "hybrid-diesel",
            "hybrid elektro/diesel",
            "hybrid (diesel/elektro), biodiesel geeignet, plug-in-hybrid",
            "hybrid (diesel/elektro), biodiesel geeignet"
        ],
        "diesel": [
            "diesel, biodiesel geeignet",
            "diesel, e10-geeignet",
            "diesel, biodiesel geeignet, pflanzenöl geeignet"
        ],
        "lpg": [
            "autogas (lpg)",
            "gas licuado (glp)",
            "flüssiggas/autogas (lpg)",
            "autogas (lpg), e10-geeignet"
        ],
        "cng": [
            "erdgas (cng)",
            "gecomprimeerd aardgas",
            "erdgas h",
            "erdgas l",
            "gaz naturel comprimé",
            "gas natural (cng)",
            "biogas/bio-erdgas"
        ],
        "ethanol": [
            "éthanol",
            "ethanol"
        ],
        "biodiesel": [
            "biodiesel"
        ],
        "other": [
            "autres",
            "altro",
            "sonstige",
            "andere",
            "otros",
            "overig",
            "pflanzenöl"
        ],
        "unknown": [
            "b", "d", "e", "o", "c", "l",
            "2", "3"
        ]
    },
    "body_type": {
        "suv_offroad_pickup": [
            "suv/geländewagen/pickup",
            "suv/fuoristrada/pick-up",
            "suv/4x4/pickup",
            "suv/terreinwagen/pick-up",
            "suv/4x4/pick-up",
            "geländewagen/pickup",
            "suv / geländewagen",
            "suv of terreinwagen",
            "offroad"
        ],
        "small_car": [
            "kleinwagen",
            "coche pequeño",
            "citadine",
            "city car",
            "stadswagen",
            "smallcar",
            "klein-/ kompaktwagen"
        ],
        "van": [
            "van/kleinbus",
            "monovolumen",
            "furgoni/van",
            "mpv",
            "monospace",
            "kleinbus",
            "kombi/van",
            "kombi / family van",
            "combi/van",
            "station wagon/monovolume"
        ],
        "station_wagon": [
            "estatecar",
            "stationwagon"
        ],
        "coupe": [
            "coupãƒâ©",
            "sportwagen/coupé",
            "sportwagen / coupé"
        ],
        "convertible": [
            "cabrio/roadster"
        ],
        "sports_car": [
            "sportscar"
        ],
        "commercial": [
            "transporter",
            "bedrijfswagen",
            "utilitaire",
            "kastenwagen",
            "pritsche/plane",
            "kastenwagen hochdach",
            "pritschenwagen",
            "gesloten bestelwagen",
            "fourgon tôlé",
            "koffer",
            "fahrgestell",
            "kipper",
            "furgone con tetto alto",
            "kühl-/iso-/frischdienst",
            "verkaufswagen / imbisswagen",
            "verhoogde bestelwagen",
            "open laadbak",
            "kastenwagen lang",
            "dekzeil",
            "chassis",
            "camionnette à toit surélevé",
            "camion plateau plat",
            "autotransporter",
            "autotelaio"
        ],
        "camper": [
            "furgonetas camper",
            "wohnmobil sonstige",
            "wohnmobil pickup",
            "camper (altro)"
        ],
        "other": [
            "sonstige",
            "altro",
            "othercar",
            "autres",
            "overig",
            "andere",
            "otros"
        ]
    },
    "color": {
        "white": [
            "weiãƒå¸",
            "weiss"
        ],
        "blue": [
            "blu/azzurro"
        ],
        "green": [
            "grãƒâ¼n",
            "grã¼n",
            "grün"
        ],
        "silver": [
            "plateado"
        ],
        "brown": [
            "marrón"
        ],
        "orange": [
            "orange"
        ],
        "beige": [
            "beige"
        ],
        "purple": [
            "violett",
            "lilla",
            "mauve"
        ],
        "burgundy": [
            "burdeos"
        ],
        "gold": [
            "gold"
        ],
        "bronze": [
            "bronze",
            "bronzo",
            "brons",
            "bronce"
        ],
        "unknown": [
            "14", "6", "9", "15", "2",
            "13", "17", "5", "4", "7", "10"
        ]
    }
}


for field_name, categories in ADDITIONAL_MAPPING.items():

    for normalized_value, raw_values in categories.items():

        CATEGORY_MAPPING[field_name].setdefault(
            normalized_value,
            []
        ).extend(raw_values)


def init_dictionaries() -> None:
    """Initialize category mapping dictionaries."""

    records = []

    for field_name, categories in CATEGORY_MAPPING.items():

        for normalized_value, raw_values in categories.items():

            for raw_value in raw_values:

                records.append((
                    field_name,
                    raw_value.strip().casefold(),
                    normalized_value
                ))

    query = """
        INSERT INTO ref_category_mapping (
            field_name,
            raw_value,
            normalized_value
        )
        VALUES (?, ?, ?)

        ON CONFLICT (field_name, raw_value)
        DO UPDATE SET
            normalized_value = excluded.normalized_value

        WHERE ref_category_mapping.normalized_value
              IS NOT excluded.normalized_value
    """

    with database_session() as connection:
        connection.executemany(query, records)

    logger.info(
        "Category dictionaries initialized: %d mappings",
        len(records)
    )


def load_category_mapping(field_name: str) -> dict:
    """Load category mapping from the database."""

    with database_session() as connection:

        rows = connection.execute("""
            SELECT raw_value, normalized_value
            FROM ref_category_mapping
            WHERE field_name = ?
        """, (field_name,)).fetchall()

    return {
        row["raw_value"]: row["normalized_value"]
        for row in rows
    }
