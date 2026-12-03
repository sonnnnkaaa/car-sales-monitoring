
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
