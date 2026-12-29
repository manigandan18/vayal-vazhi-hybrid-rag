# CORRECTIONS MADE BY A PERSON, after comparing the LLM's facts with the TNAU page
# (only data here, no logic)

# Each line: (state, scheme, benefit, correct amount)
#   benefit already in the facts -> its amount is changed
#   benefit not in the facts     -> it is added
#   amount is None               -> the benefit is removed
BENEFITS = [
    # The LLM wrote "50% cost" for the training. That amount is for the seeds
    ("Tamil Nadu", "Seed Village Scheme", "Training on seed production technology",
     "Three days training, 50 farmers per training"),

    # Seeds are not free, and "Guidelines" is a condition, not a benefit
    ("Tamil Nadu", "Seed Multiplication Scheme of Paddy", "Source seed supply by the Department of Agriculture",
     "On payment"),
    ("Tamil Nadu", "Seed Multiplication Scheme of Paddy", "Guidelines for maintaining Quality", None),

    # The LLM left out the repayment period of the loans
    ("Central", "Crop Loan", "Crop Loan", "Repayment within 18 months"),
    ("Central", "Produce Marketing Loan", "Produce Marketing Loan", "Repayment within 6 months"),
    ("Central", "Agricultural Term Loan", "Agricultural Term Loan", "Repayment between 3 and 15 years"),

    # This is the government's budget, not money for a farmer
    ("Kerala", "Rashtriya Krishi Vikas Yojana (RKVY)", "Allocation for the scheme", None),

    # The LLM missed 2 of the 7 points
    ("Kerala", "Macro Management Rice Development Schemes", "Seed production programmes", "Not stated"),
    ("Kerala", "Macro Management Rice Development Schemes", "Land and other infrastructure development", "Not stated"),
]

# (state, scheme) -> a line to add in front of the eligibility
ELIGIBILITY = {
    ("Tamil Nadu", "National Food Security Mission (NFSM) - Rice"):
        "Only in Nagapattinam, Pudukkottai, Ramnad, Sivaganga and Tiruvarur districts. ",
}

# The same officer written in different ways -> one name
BLOCK_OFFICERS = "Assistant Seed Officer / Deputy Agricultural Officer / Agricultural Officer at the Block Level"
CHIEF_ENGINEER = "Chief Engineer, Agricultural Engineering Department, Nandanam, Chennai-35"
OFFICERS = {
    "Assistant Seed Officer at the Block Level": BLOCK_OFFICERS,
    "Deputy Agricultural Officer at the Block Level": BLOCK_OFFICERS,
    "Agricultural Officer at the Block Level": BLOCK_OFFICERS,
    "Executive Engineer, AED in District": "Executive Engineer, AED in the District",
    CHIEF_ENGINEER: CHIEF_ENGINEER + ". Phone 2435 2686, 2435 2622",
}

# An officer's name must have one of these words. This removes departments and companies
OFFICER_WORDS = ["Officer", "Engineer", "Director", "Adviser"]