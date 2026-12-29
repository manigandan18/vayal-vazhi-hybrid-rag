# LISTS USED BY THE SCRAPER (only data here, no logic)

# Every scheme, in the same order as on the page.
# Each line has 3 parts: (state, how the heading starts on the page, clean name for our file)
SCHEMES = [
    # ----- Tamil Nadu (12) -----
    ("Tamil Nadu", "A. Seed Multiplication", "Seed Multiplication Scheme of Paddy"),
    ("Tamil Nadu", "Cereals Development", "Cereals Development Programme - Paddy"),
    ("Tamil Nadu", "3. Tamil Nadu Agricultural Modernization", "IAMWARM - Modernization and Water Bodies Restoration"),
    ("Tamil Nadu", "4. Seed Village", "Seed Village Scheme"),
    ("Tamil Nadu", "5. National food security", "National Food Security Mission (NFSM) - Rice"),
    ("Tamil Nadu", "1. Agricultural Mechanisation", "Agricultural Mechanisation Programme"),
    ("Tamil Nadu", "2. Land Development", "Land Development Scheme"),
    ("Tamil Nadu", "3. National Agriculture Development", "National Agriculture Development Programme (NADP)"),
    ("Tamil Nadu", "4. Rain Water Harvesting", "Rain Water Harvesting and Runoff Management Programme"),
    ("Tamil Nadu", "5. Replacement of old", "Replacement of Old Pumpsets with New Pumpsets"),
    ("Tamil Nadu", "Promoting SRI", "Promoting SRI through Demonstrations"),
    ("Tamil Nadu", "Distribution of Conoweeder", "Conoweeder and Marker for Women Self Help Groups"),

    # ----- Kerala (6) -----
    ("Kerala", "1. Crop Insurance", "Crop Insurance Scheme"),
    ("Kerala", "2. National Agricultural Insurance", "National Agricultural Insurance Scheme (NAIS)"),
    ("Kerala", "3. Schemes for Integrated", "Integrated Pest Management System"),
    ("Kerala", "4. Sustainable Development", "Sustainable Development of Rice Based Farming System"),
    ("Kerala", "5. Rashtriya Krishi", "Rashtriya Krishi Vikas Yojana (RKVY)"),
    ("Kerala", "6. Schemes under", "Macro Management Rice Development Schemes"),

    # ----- Karnataka (6): these come from a table, so the heading has " | " in it -----
    ("Karnataka", "1. | Rashtriya Krishi", "Rashtriya Krishi Vikas Yojana (RKVY)"),
    ("Karnataka", "2. | National Agricultural", "National Agricultural Insurance Scheme (NAIS)"),
    ("Karnataka", "3. | Minikit", "Minikit Programme for Rice"),
    ("Karnataka", "4. | Promotion of", "Promotion of Integrated Pest Management"),
    ("Karnataka", "5. | Gramin", "Gramin Bhandaran Yojana (Rural Storage)"),
    ("Karnataka", "6. | Pledge", "Pledge Loan Scheme"),

    # ----- Central (9) -----
    ("Central", "1. Institutional Credit", "Institutional Credit Facilities (Overview)"),
    ("Central", "Crop Loan |", "Crop Loan"),
    ("Central", "Produce Marketing Loan |", "Produce Marketing Loan"),
    ("Central", "Kisan Credit Card", "Kisan Credit Card Scheme (KCCS)"),
    ("Central", "Agricultural Term Loan |", "Agricultural Term Loan"),
    ("Central", "2.Integrated Cereal", "Integrated Cereal Development Programme (ICDP) - Rice"),
    ("Central", "3. Minikit", "Minikit Programme for Rice"),
    ("Central", "4. Minimum support", "Minimum Support Price Scheme"),
    ("Central", "5. National Agricultural Insurance", "National Agricultural Insurance Scheme (NAIS)"),
]

# Junk lines: column titles, group headings and "Top" links. We ignore lines that start with these
SKIP = ("Top", "Tamil Nadu", "Kerala", "Karnataka", "Central Schemes", "II. Farm", "Macro Management Mode",
        "2. Assistance to farmers", "Short term and", "Long term", "Name of", "Particulars", "Details of Crop",
        "Details of National", "Details of Schemes", "Details of Sustainable", "Details of Rashtriya",
        "Sl No", "Welfare Scheme")

# Spelling mistakes on the page: "wrong": "right"
FIXES = {
    "bythem": "by them",
    "Certifiedseeds": "Certified seeds",
    "CropLoan": "Crop Loan",
    "Agricult-ural": "Agricultural",
    "otherFarm": "other Farm",
    "or50%": "or 50%",
    "lass than": "less than",
    "hectre.": "hectare. ",
    "&amp;": "&",
}