# SAMPLE QUESTIONS: shown in the foldable area on the Chat page
#
# To add a question, write one more line. To add a group, copy a whole block.
# All of these fit the state "Tamil Nadu" with Central schemes

SAMPLES = {
    "Loans": [
        "I need a loan for paddy crop",
        "How long is a Kisan Credit Card valid, and what is its minimum credit limit?",
        "How much can I borrow by pledging my harvest, and for how many months?",
        "Which loan can I use to buy farm machines?",
    ],
    "Subsidies": [
        "How much subsidy will an SC farmer get for a 5 HP pumpset?",
        "I am not an SC/ST farmer. What subsidy can I get for a 3 HP pumpset?",
        "How much subsidy is there for a farm pond on my own patta land?",
        "Is there a subsidy for seeds?",
    ],
    "Machines and prices": [
        "What is the hourly rent for a tractor from the Agricultural Engineering Department?",
        "What help is there to buy a paddy transplanter in Tiruvarur under the National Food Security Mission?",
        "What is the minimum support price for Grade A paddy?",
    ],
    "Insurance and officers": [
        "Will I get money if my crop is destroyed?",
        "How is the National Agricultural Insurance Scheme funded?",
        "Which schemes does the Assistant Executive Engineer handle?",
    ],
    "தமிழ் / Tanglish": [
        "நெல் பயிர் கடன் வேண்டும்",
        "விதைக்கு மானியம் உள்ளதா?",
        "payir azhinja kaasu kidaikuma",
        "vidhai ku maniyam iruka",
    ],
    "Test the bot": [
        "What are all the schemes?",
        "How much money does PM Kisan give every year?",       # not in our data, so good for the web search switch
        "Who won the cricket match yesterday?",                # the guardrail should stop this
    ],
}
