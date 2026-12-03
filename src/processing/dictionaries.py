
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
