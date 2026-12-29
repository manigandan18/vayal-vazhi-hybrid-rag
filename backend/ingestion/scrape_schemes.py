# STEP 1 OF THE PROJECT: read the TNAU web page and save it as a clean file
#
# INPUT : the TNAU web page
# OUTPUT: data/processed/schemes.md
#
# Run from the backend folder:  python3.12 -m ingestion.scrape_schemes

import requests                  # brings a web page to our computer
from bs4 import BeautifulSoup    # finds things inside a web page

# Our own files: settings come from config.py, the lists from scheme_headings.py
from config import RAW_FILE, SCHEMES_FILE, SOURCE_URL
from ingestion.scheme_headings import FIXES, SCHEMES, SKIP


# ================= PART 1: DOWNLOAD THE PAGE =================

response = requests.get(SOURCE_URL, timeout=60)      # wait up to 60 seconds
response.raise_for_status()                          # stop here if the site gives an error

# Keep a copy of the page, so we can check it later
RAW_FILE.parent.mkdir(parents=True, exist_ok=True)   # make the folder if it is missing
RAW_FILE.write_bytes(response.content)

# Remove extra spaces and line breaks, then give the page to BeautifulSoup
html = response.content.decode("utf-8", errors="replace")
html = " ".join(html.split())
soup = BeautifulSoup(html, "html5lib")               # html5lib repairs broken HTML


# ================= PART 2: MARK WHERE EACH LINE ENDS =================
# Without this, two lines get glued together: "Rs.800Conoweeder"

for tag in soup.find_all(["br", "p", "td"]):         # line break, paragraph, table cell
    tag.append("\n")                                 # "\n" means "start a new line"

for tag in soup.find_all("li"):                      # one point in a bullet list
    tag.append("; ")


# ================= PART 3: TURN EVERY TABLE INTO PLAIN LINES =================

for table in soup.find_all("table"):

    # Some tables only hold other tables. Leave them, we want the inner ones
    if table.find("table"):
        continue                                     # go to the next table

    # If the first row is merged, merged cells here are only headings
    first_row = table.find("tr")
    first_row_is_merged = first_row.find("td", colspan=True)

    lines = []                                       # the lines we make from this table
    for row in table.find_all("tr"):

        # 3a. Collect the text of every cell in this row
        cells = []
        for cell in row.find_all("td"):
            text = " ".join(cell.text.split())       # remove extra spaces
            if text == "" or text == ":":
                continue                             # empty cell: go to the next cell

            columns = int(cell.get("colspan", 1))    # how many columns this cell covers
            if first_row_is_merged:
                columns = 1                          # a heading: use it only once

            for i in range(columns):                 # merged value: repeat for each column
                cells.append(text)

        if len(cells) == 0:
            continue                                 # empty row: go to the next row

        # 3b. Join the cells into one line
        last_cell = cells[-1]                        # [-1] means the last one
        if "at the" in last_cell and "Level" in last_cell:
            # Example: "... Officer at the Block Level". Give the officer a separate line
            cells.pop()                              # take the officer out of the row
            lines.append(" | Eligibility: ".join(cells))
            lines.append("Officer to contact: " + last_cell)
        elif len(cells) == 2:
            lines.append(": ".join(cells))           # Example: "Eligibility: Any farmer"
        else:
            lines.append(" | ".join(cells))          # Example: "1 | Tractor | 265"

    # 3c. Put our plain lines on the page in place of the table
    table.replace_with("\n" + "\n".join(lines) + "\n")


# ================= PART 4: SPLIT THE LINES INTO SCHEMES =================

page_text = soup.text                                # the whole page as plain text

# Correct the spelling mistakes
for wrong, right in FIXES.items():
    page_text = page_text.replace(wrong, right)

markdown = ""                                        # the final file, we add to it line by line
found = 0                                            # how many schemes we have met so far
current_state = ""                                   # the state we are in now

for line in page_text.split("\n"):
    line = " ".join(line.split())                    # remove extra spaces

    # Is this line the heading of the next scheme in our list?
    is_heading = False
    if found < len(SCHEMES):
        state, heading, name = SCHEMES[found]
        is_heading = line.startswith(heading)

    if is_heading:
        if state != current_state:                   # we have reached a new state
            markdown += "# " + state + "\n\n"
            current_state = state
        markdown += "## " + name + "\n\n"            # start the new scheme
        markdown += line + "\n\n"
        found = found + 1

    elif line == "" or line == ";" or line.startswith(SKIP):
        continue                                     # junk line: ignore it

    elif found > 0:
        markdown += line + "\n\n"                    # a fact of the current scheme


# ================= PART 5: SAVE THE FILE =================

SCHEMES_FILE.parent.mkdir(parents=True, exist_ok=True)
SCHEMES_FILE.write_text(markdown, encoding="utf-8")

print("Saved", found, "of", len(SCHEMES), "schemes")
if found < len(SCHEMES):
    print("Could not find the heading:", SCHEMES[found][1])