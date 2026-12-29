# Hybrid RAG Chatbot on Paddy Schemes

A chatbot that answers farmers' questions about paddy schemes: which scheme fits, how much subsidy it gives, who can apply and which officer to meet.

![A 40-second tour of the app](screenshots/vayal_vazhi_demo.gif)

It combines three kinds of search:

- **Vector search (RAG):** finds schemes by meaning, even when the farmer uses different words.
- **Keyword search (BM25):** finds schemes with the same words, such as "farm pond" or "5 HP".
- **Knowledge Graph:** stores exact facts and the links between them, such as scheme → subsidy → farmer group.

**Data source:** [TNAU Agritech Portal – Paddy Schemes](https://agritech.tnau.ac.in/expert_system/paddy/Schemes.html)

> This is a course project (Social Eagle AI, Week 2 Workathon). The amounts are as given on the TNAU page.

## Result

15 test questions, answered by 3 RAG types with `gpt-4o-mini` and K = 4:

| RAG type | Fully correct | Right scheme | Right facts | No extra schemes | Faithfulness | Relevancy | Seconds | Tokens |
|---|---|---|---|---|---|---|---|---|
| Basic RAG (FAISS only) | 11 of 15 | 0.87 | 0.73 | 0.87 | 0.84 | 0.77 | 4.1 | 1,281 |
| Hybrid RAG (FAISS + graph) | 12 of 15 | 1.00 | 0.93 | 0.87 | 0.84 | 0.81 | 5.2 | 2,233 |
| Full pipeline | **15 of 15** | 1.00 | 1.00 | 1.00 | 0.91 | 0.91 | 12.7 | 4,464 |

"Fully correct" means all three Python checks passed: the right scheme was found, the expected facts are in the answer, and the answer names no scheme that does not fit. This is why the full pipeline is the default on the screen. More in [Evals](#evals).

This table is from the first run, before BM25. The LLM does not write the same answer every time, so we run the test more than once:

| Fully correct | Run 1, before BM25 | Run 2, with BM25 |
|---|---|---|
| Basic RAG | 11 of 15 | 11 of 15 |
| Hybrid RAG | 12 of 15 | 10 of 15 |
| Full pipeline | **15 of 15** | **14 of 15** |

The full pipeline was the best in both runs. Why Hybrid did not improve: [Did BM25 improve the answers?](#did-bm25-improve-the-answers)

## Contents

- **The project:** [Status](#status) · [The screen](#the-screen) · [How it works](#how-it-works) · [Built with](#built-with) · [Folder structure](#folder-structure)
- **Using it:** [Run with Docker](#run-with-docker) · [Run without Docker](#run-without-docker) · [Settings](#settings-you-can-change) · [Good to know](#good-to-know)
- **The pages explained:** [Flow](#how-the-flow-page-works) · [Compare](#how-the-compare-page-works) · [Evals](#evals)
- **How it was built:** [The data](#the-data) · [Knowledge Graph](#knowledge-graph) · [Hybrid search](#hybrid-search) · [Comparing the RAG types](#comparing-the-rag-types) · [Cache](#saving-tokens-the-cache) · [Fallback LLM](#if-openai-fails-the-fallback-llm)
- **Why it is built this way:** [Decisions](#decisions-we-took)
- **What we learned:** [Test results](#test-results-so-far) · [Known issues](#known-issues)

## Status

| Part | State |
|---|---|
| Scraper, FAISS, Knowledge Graph (33 schemes) | Done and checked against the page |
| Basic, Hybrid, Corrective and Fusion RAG | Done, tried with real questions |
| Full pipeline (Fusion + Corrective + Self) | Done, 15 and 14 of 15 test questions in two runs |
| Self RAG alone (new checker) | Built. Its checker was tested as a part of the full pipeline |
| API, screen, step log, answer cache, DeepEval scores | Done, tried with real questions in Hybrid RAG |
| Input guardrail (NeMo) | Done. Lets farming questions through and blocked a cricket question |
| Compare page | Done, tried with a real question |
| Scorecard, 15 test questions | Done for 3 RAG types |
| Voice input, light and dark theme | Built, tested with a stand-in microphone and voice model |
| Fallback LLM | Built, tested only with stand-in replies |
| Keyword search (BM25) | Done, tried on all 15 test questions |
| Web search in Corrective RAG | Done. Found the PM Kisan amount with links to pmkisan.gov.in. Its own test, not yet in the app |
| Docker | Done. All 3 containers run, and chat, cache and guardrail work in it |

## The screen

| Page | What it shows |
|---|---|
| Home | What the chatbot does, the steps of a question, and what each RAG type does |
| Chat | Six topics to click, a foldable list of sample questions, the answer, its DeepEval scores, tokens, and the sources with their place in FAISS, BM25 and the graph |
| Flow | How the question changed on the way, and every step: what went in, what came out, time and tokens |
| Compare | The same question answered by two RAG types |
| Scorecard | The marks of each RAG type on our 15 test questions |
| Logs | All earlier questions, and the tokens saved by the cache |

On the left side you can choose the state, RAG type and answer language, and switch vector search, BM25, Knowledge Graph, web search, sources, cache and scoring on or off. "More settings" has K, temperature, the guardrail and the fallback LLM.

**Light or dark:** the "Dark theme" switch is at the top of the left side. It changes the whole app, so two people using the same app see the same theme.

**Voice:** click the microphone in the question box on the Chat page, speak in Tamil or English, and send. OpenAI's `gpt-transcribe` turns the voice into text, and from there it goes the same way as a typed question. The Flow page then shows "You said". The recording is sent to OpenAI, but the app does not save it. Browsers allow the microphone only on `localhost` or on an https address.

### How the Flow page works

Every important function in the backend has `@log_step` above it. When the function runs, `flow_log.py` writes down five things: its name, what went in, what came out, the seconds and the tokens. The finished list is saved in `data/logs`, and the Flow page draws it.

A real question, asked with Hybrid RAG:

| Step | What happened to "விதைக்கு மானியம் உள்ளதா?" | Tokens |
|---|---|---|
| 1. Cache | Not asked before, so go on | 0 |
| 2. Guardrail | A farming question, so go on | not counted |
| 3. Translate | "Is there a subsidy for seeds?" | 171 |
| 4. FAISS | 4 schemes, best one: Seed Multiplication Scheme | 0 (the embedding is not counted) |
| 5. Choose for the graph | The LLM picks 4 scheme names | 626 |
| 6. Neo4j | The exact facts of these 4 schemes | 0 |
| 7. Join (RRF) | 6 schemes in one list | 0 |
| 8. Write | The answer | 2,138 |
| 9. Language | English was chosen, so nothing to change | 0 |

If the answer came from the cache, the page shows the steps of the first time.

### How the Compare page works

1. Type one question and choose two RAG types.
2. The backend answers it twice, one after the other, with the same settings (state, K, temperature, language).
3. Both answers are shown side by side, with scores, tokens, time and sources.

Only the RAG type is different, so a difference in the answer comes mainly from the RAG type. Look at three things: is the scheme right, are the scores better, and how many extra tokens did it cost? "See every step" opens the flow of either answer.

Compare is for **one** question. For a fair result over 15 questions, use the scorecard.

## How it works

![Architecture: build the knowledge, find the schemes, check and show the answer](screenshots/architecture.png)

The same flow as a Mermaid chart:

```mermaid
flowchart TD
    A[TNAU web page] -->|requests + BeautifulSoup| B[schemes.md<br/>33 schemes]
    B -->|one scheme = one chunk| C[OpenAI embeddings]
    C --> D[(FAISS<br/>same meaning)]
    B --> F[(BM25<br/>same words)]
    B -->|LLM picks out the facts| E[(Neo4j graph)]

    Q[Question in English,<br/>Tamil or Tanglish] --> X{Cache: same question<br/>and settings before?}
    X -->|yes| R
    X -->|no| U[Guardrail: a farming question?]
    U --> T[Translate to English]
    T --> D
    T --> F
    T --> E
    D --> M[RRF joins the lists]
    F --> M
    E --> M
    M --> K[Corrective: remove<br/>schemes that do not help]
    K --> L[LLM writes the answer]
    K -.->|nothing useful,<br/>and web search is on| W[Search government sites]
    W -.-> R
    L --> N[Self: check the answer]
    N --> R[Answer + sources + scores]
```


## Built with

| Part | Tool |
|---|---|
| Scraping | requests, BeautifulSoup, html5lib |
| RAG pipeline | LangChain |
| Vector database | FAISS |
| Keyword search | BM25 (`rank-bm25`) |
| Web search (optional) | OpenAI `web_search`, government sites only |
| Knowledge Graph | Neo4j |
| Guardrail | NeMo Guardrails |
| Scores and evals | DeepEval |
| API | FastAPI |
| Screen | Streamlit |
| Embeddings | OpenAI `text-embedding-3-small` |
| Chat model | OpenAI `gpt-4o-mini` |
| Voice to text | OpenAI `gpt-transcribe` |

`gpt-4o-mini` shuts down on 14 January 2027. To switch, change two lines in `backend/config.py`: `CHAT_MODEL = "gpt-6-luna"` and `REASONING_EFFORT = "none"`.

## Folder structure

```
Hybrid_RAG_agri_schemes/
├── backend/
│   ├── config.py                  # all settings in one place
│   ├── main.py                    # the API
│   ├── chatbot.py                 # runs one question and saves its log
│   ├── llm.py                     # OpenAI, or the fallback LLM if OpenAI fails
│   ├── cache.py                   # answers the same question again without tokens
│   ├── scheme_list.py             # "what are all the schemes?", read straight from the file
│   ├── voice.py                   # spoken question → text
│   ├── flow_log.py                # @log_step writes down every step
│   ├── start.py                   # Docker starts here
│   ├── check_setup.py             # checks keys, files and Neo4j
│   ├── ingestion/                 # run once, to prepare the data
│   │   ├── scheme_headings.py     #   scheme list, junk lines, spelling fixes
│   │   ├── scrape_schemes.py      #   web page → schemes.md
│   │   ├── build_vectors.py       #   schemes.md → FAISS
│   │   ├── extract_facts.py       #   LLM reads schemes.md → scheme_facts.json
│   │   ├── fact_corrections.py    #   mistakes corrected by a person
│   │   └── build_graph.py         #   scheme_facts.json → Neo4j
│   ├── retrieval/                 # finds the facts
│   │   ├── translate.py           #   Tamil / Tanglish → English
│   │   ├── vector_search.py       #   question → best schemes by meaning (FAISS)
│   │   ├── keyword_search.py      #   question → schemes with the same words (BM25)
│   │   ├── web_search.py          #   last step of Corrective RAG, if switched on
│   │   ├── graph_search.py        #   question → exact facts (Neo4j)
│   │   └── hybrid_merge.py        #   joins the lists with RRF
│   ├── rag_modes/                 # one file for each RAG type
│   │   ├── basic_rag.py           #   FAISS only
│   │   ├── hybrid_rag.py          #   FAISS + BM25 + graph
│   │   ├── fusion_rag.py          #   asks the question in 4 ways
│   │   ├── corrective_rag.py      #   checks the schemes before answering
│   │   ├── self_rag.py            #   checks the answer before showing it
│   │   ├── full_pipeline.py       #   fusion + corrective + self
│   │   ├── write_answer.py        #   shared by the RAG types
│   │   ├── officer_check.py       #   free checks about officers and their schemes
│   │   └── reply_language.py      #   answer in Tamil or Tanglish
│   ├── guardrails/input_guard.py  # stops questions that are not about farming
│   ├── evals/live_score.py        # DeepEval scores of one answer
│   └── prompts/                   # prompts are kept out of the code
├── frontend/
│   ├── app.py                     # the pages and settings (Streamlit)
│   ├── samples.py                 # the sample questions of the Chat page
│   ├── pieces.py                  # makes the HTML: home page, flow, sources, scores
│   ├── style.css, hero.svg        # colours, and our own paddy field picture
│   └── static/                    # Anek Tamil font (open licence)
├── data/
│   ├── raw/                       # saved copy of the web page
│   ├── processed/                 # schemes.md (deliverable 1) and scheme_facts.json
│   ├── faiss_index/               # vector database, can be rebuilt
│   ├── cache/                     # saved answers, one file each
│   └── logs/                      # one file for every question asked
├── evaluation/
│   ├── questions.json             # 15 test questions with the expected answers
│   └── run_evals.py               # makes the scorecard
├── tests/                         # free tests, no OpenAI needed
├── screenshots/                   # pictures of every page, and the demo GIF and MP4
└── docker-compose.yml             # neo4j + backend + frontend
```

## The data

33 schemes: Tamil Nadu 12, Kerala 6, Karnataka 6, Central 9.

The page has 25 tables, many inside other tables, and no common heading style. Decisions we made:

- **Headings are listed by hand.** We tried to find them automatically. The rule "line starts with a number or letter" found only 20 of the 33 schemes and also picked 10 wrong lines. Only the headings are listed. Every fact is read from the page.
- **Merged cells are repeated.** In the pumpset table, one cell (Rs.1500) covers both farmer groups. We read its `colspan` and give the value to both. If the first row of a table is merged, its merged cells are only headings and are not repeated.
- **One scheme = one chunk.** A subsidy never gets separated from its eligibility. The longest scheme is about 1,800 characters.
- **Every chunk has a `state` label.** NAIS appears under Kerala, Karnataka and Central. Without the label, a Tamil Nadu farmer could get Kerala's answer.

## Decisions we took

| Topic | We decided | Why | What we left out |
|---|---|---|---|
| Scheme headings | A list written by hand | Automatic rules found only 20 of 33 | A new page would need a new list |
| Merged table cells | Repeat the value in both columns | Otherwise one farmer group loses its amount | |
| Chunks | One scheme = one chunk | An amount stays with its eligibility | Chunk size and overlap settings |
| Languages | Translate to English first, answer in English, then change the language | The data is English. Tamil questions found the wrong scheme before | A Tamil copy of the data |
| Hybrid search | FAISS + BM25 + Knowledge Graph, joined with RRF | Meaning, words and facts each find things the others miss | A separate re-ranking model |
| Graph query | The LLM fills a form, Python runs one fixed query | The LLM cannot write a wrong query or delete data | Free questions in Cypher |
| Graph facts | The LLM extracts, Python checks numbers, a person corrects | The LLM made small mistakes that only reading found | |
| Corrective RAG | The LLM grades every scheme, one retry, web search optional | A score limit does not work: a wrong scheme scored 0.445 and a right one 0.438 | Web search by default |
| Self RAG | Check the answer, rewrite it once | More rounds cost tokens and can go in circles | The special tokens of the original paper |
| Default RAG type | Full pipeline | The best one in both test runs | Hybrid, which uses half the tokens |
| Cache | Only for exactly the same question and settings | Similar questions can have different amounts | Matching by meaning |
| Marks | Python checks and DeepEval together | DeepEval gave 1.00 to a confusing answer | Trusting only an LLM judge |
| Model | `gpt-4o-mini`, temperature 0 | Cheap, and the answers stay steady | Bigger models |
| Old amounts | Shown as on the TNAU page, with a warning to ask the officer | The page is the source of this project | Updating the amounts from other sites |

## Test results so far

### Translating the question first makes a big difference

The data is in English. Without translation, Tamil and Tanglish questions found the wrong scheme.

| Question | Before translation | After translation |
|---|---|---|
| I need a loan to grow paddy | 0.551 Crop Loan ✅ | 0.553 Crop Loan ✅ |
| நெல் பயிர் கடன் வேண்டும் | 0.226 Rain Water Harvesting ❌ | 0.637 Crop Loan ✅ |
| nel payir kadan venum | 0.219 Rain Water Harvesting ❌ | 0.637 Crop Loan ✅ |
| vidhai ku maniyam iruka | 0.214 IAMWARM ❌ | 0.526 Seed Multiplication ✅ |

Score: 1 is a perfect match.

### A score alone cannot tell if a result is right

| Question | Top result | Score | In our data? |
|---|---|---|---|
| crop insurance | NAIS (Central) | 0.438 | Yes |
| How much money does PM Kisan give? | Kisan Credit Card | 0.445 | No |

The wrong result scored higher, because the word "Kisan" matched. So Corrective RAG asks the LLM whether a scheme really answers the question, instead of using a score limit.

### Basic RAG answers

| Question | Result |
|---|---|
| Subsidy for an SC farmer, 5 HP pumpset | ✅ Rs.6000 or 50%, whichever is less, with the officer |
| PM Kisan amount (not in our data) | ✅ "I could not find this in the TNAU scheme page." |
| Loan for paddy, asked in Tanglish and Tamil | ❌ FAISS put Crop Loan first, but the LLM wrote about a seed subsidy |

## Known issues

| Issue | Plan |
|---|---|
| Tamil answers sometimes use a wrong word, such as பாசி for paddy | Add farming word hints, or use a stronger model for this step |

**Number check:** when an answer is changed to Tamil or Tanglish, Python compares the numbers in both versions. If they differ, the English answer is shown. We added this after the LLM once wrote an amount that was not in the data. It catches wrong numbers, not wrong words.

## Knowledge Graph

```mermaid
flowchart LR
    S((Pumpset<br/>Replacement)) -->|IN_STATE| T((Tamil Nadu))
    S -->|GIVES| A((Rs.6000 or 50%))
    S -->|GIVES| B((Rs.5000 or 25%))
    S -->|CONTACT| O((Assistant<br/>Executive Engineer))
    A -->|FOR| G((SC/ST farmers))
    B -->|FOR| H((Other farmers))
```

This picture shows part of one scheme.

### The real graph in Neo4j

Screenshots from Neo4j Aura, made with the read-only queries below. Colours: dark teal = scheme, purple = benefit, green = farmer group, blue = officer, tan = state.

**One scheme:** Replacement of Old Pumpsets, with its 4 officers, 5 benefits and the farmer group each benefit is for.

![One scheme in Neo4j](screenshots/neo4j_one_scheme.png)

```cypher
MATCH p = (s:PaddyScheme)-[*1..2]->(x)
WHERE s.name CONTAINS 'Pumpsets'
RETURN p
```

**One officer:** the Assistant Executive Engineer and the 4 schemes they handle. This is how the app answers "Which schemes does the Assistant Executive Engineer handle?"

![One officer and their schemes in Neo4j](screenshots/neo4j_officer_schemes.png)

```cypher
MATCH p = (s:PaddyScheme)-[:CONTACT]->(o:Officer)
WHERE o.name CONTAINS 'Assistant Executive Engineer'
OPTIONAL MATCH q = (s)-[:GIVES]->(b:SchemeBenefit)-[:FOR]->(g:FarmerGroup)
OPTIONAL MATCH r = (s)-[:IN_STATE]->(t:State)
RETURN p, q, r
```

**The whole paddy graph:** each star is one state with its schemes around it.

![The whole paddy graph in Neo4j](screenshots/neo4j_full_graph.png)

```cypher
MATCH p = (s:PaddyScheme)-[r]->(x)
RETURN p
LIMIT 300
```

| Node | Example |
|---|---|
| `PaddyScheme` | Replacement of Old Pumpsets with New Pumpsets |
| `State` | Tamil Nadu |
| `SchemeBenefit` | Pump sets of 5 HP and above, Rs.6000 or 50% |
| `FarmerGroup` | SC/ST farmers |
| `Officer` | Assistant Executive Engineer, AED |

### How the facts are made

1. **By hand first.** We loaded one scheme by hand, so we knew what a correct graph looks like.
2. **The LLM reads all 33 schemes.** It fills a fixed form (structured output) with the eligibility, benefits, farmer groups and officers.
3. **Python checks the numbers.** It reports any number the LLM invented and any rupee amount it missed.
4. **A person reads the result.** The LLM got most facts right. These mistakes passed the number checks and were found by reading:

| Mistake | Correction |
|---|---|
| Seed Village training "at 50% cost" | The 50% is for the seeds. The training is three days, 50 farmers each |
| Repayment period of 3 loans left out | Added: 18 months, 6 months, 3 to 15 years |
| Kerala's RKVY budget listed as a farmer's benefit | Removed |
| Departments and companies listed as officers | Removed by a rule |
| Same officer written in different ways | One name for each |

The corrections are in `backend/ingestion/fact_corrections.py`. The LLM's own output is not edited, so both can be compared.

### How the graph is searched

The LLM does not write Cypher. It fills a small form (which schemes, which farmer group, which officer), and our code runs one fixed query. So it cannot write a wrong query or delete data. Names that do not exist in the graph are ignored.

## Hybrid search

Three searches run, and their results are joined with **Reciprocal Rank Fusion (RRF)**. A scheme gets `1 / (60 + rank)` points from each list it appears in, so a scheme found by more than one search moves up.

| Search | Looks for | Strong at | Weak at |
|---|---|---|---|
| FAISS | the same meaning | "money for growing paddy" → Crop Loan | exact names and numbers |
| BM25 | the same words | farm pond, 5 HP, Grade A, Kisan Credit Card | other words for the same thing |
| Knowledge Graph | exact facts and links | all schemes of one officer, amount for one farmer group | things that are not in the graph |

### What BM25 adds

We ran BM25 alone on our 15 test questions, with the English version of each question. 14 of them have a right scheme:

- BM25 put a right scheme **first for 11** of them, and found it for **13**.
- For the farm pond subsidy, which Hybrid RAG had answered wrongly, BM25 put the right scheme first.
- It missed "Will I get money if my crop is destroyed?", because the insurance scheme uses other words. The graph finds that one.
- A scheme is kept only if it has at least half the points of the best one, so weak matches don't confuse the LLM.

### Did BM25 improve the answers?

**It improved the search, but not the marks.** We looked at every mistake in the logs:

| Question (run 2, with BM25) | Search | What went wrong |
|---|---|---|
| Farm pond, Hybrid | ✅ The right scheme moved from place 2 to **place 1** | The LLM still wrote "could not find" |
| 3 HP pumpset, Hybrid | ✅ Same 4 schemes, same order as in run 1 | The LLM took the amount of the other farmer group |
| Loan in Tamil and Tanglish, Hybrid | ✅ Crop Loan is first | The LLM also wrote about schemes that don't fit |
| Seeds in Tanglish, Hybrid | ✅ Both right schemes found | The LLM also wrote about a scheme that gives no subsidy |
| Officer, Full pipeline | ✅ All 4 schemes found | The LLM wrote only 3 of them |

So the weak part is not the search any more. It is the LLM that writes the answer. In both runs, Hybrid RAG and the full pipeline found the right scheme for every question that has one.

- **Corrective and Self RAG** help exactly here, which is why the full pipeline is better.
- **New check after run 2:** if a question names an officer, Python checks that the answer names all schemes of that officer. If one is missing, the answer is written again.

### FAISS and the graph, before BM25

Real results, searching Tamil Nadu and Central schemes:

| Question | Top result | Found by |
|---|---|---|
| Subsidy for an SC farmer, 5 HP pumpset | Pumpset Replacement | FAISS + graph |
| I need a loan for paddy crop | Crop Loan | FAISS + graph |
| Which schemes does the Assistant Executive Engineer handle? | All 4 correct schemes, and nothing else | FAISS + graph |
| How much money does PM Kisan give? (not in our data) | No scheme was found by both | FAISS or graph alone |

For the first two questions, only the right scheme was found by both searches. The wrong guesses came from one search only and ranked lower.

## Comparing the RAG types

The same questions, answered by each type:

| Question | Basic RAG | Hybrid RAG | Corrective RAG |
|---|---|---|---|
| Subsidy for an SC farmer, 5 HP pumpset | ✅ | ✅ | ✅ Removed all 5 other schemes |
| Loan for paddy, in Tanglish | ❌ Wrote about a seed subsidy | 🟡 Crop Loan first, with unrelated schemes after it | ✅ Crop Loan only |
| Schemes of the Assistant Executive Engineer (4) | Not tested | ✅ 4 of 4 | ❌ 3 of 4 (see below) |
| PM Kisan amount (not in our data) | ✅ Not found | ✅ Not found | ✅ Not found, after searching twice |

**What each type adds**

- **Hybrid RAG** joins FAISS, BM25 and the graph, so the right scheme comes first.
- **Corrective RAG** asks the LLM to grade every scheme before the answer is written. If none is useful, it rewrites the question and searches once more. If there is still nothing and "Web search if nothing is found" is on, it searches government websites.
- **Self RAG** checks the finished answer. Python looks for numbers that are not in the sources, and the LLM checks the facts and the topic. A bad answer is written again once.

- **Fusion RAG** asks the question in 4 ways. For "payir azhinja kaasu kidaikuma" (will I get money if my crop is destroyed?), FAISS missed the insurance scheme with all 4 questions, and the graph found it. On the 3 questions we tried, Fusion was not better than Hybrid.

**A mistake by the grader:** it removed Rain Water Harvesting from the officer question, although that scheme names the officer. The graph was right and the LLM was wrong. We added a Python rule: if the question names an officer of a scheme, that scheme is always kept.

## Web search in Corrective RAG

The textbook version of Corrective RAG searches the web when its own data has no answer. Ours can do that too, with four safety rules:

1. **Off by default.** The project is about the TNAU page, so normally the bot says "I could not find this".
2. **Only government sites** (`gov.in`, `nic.in`, `tnau.ac.in`), because a wrong amount can hurt a farmer. `gpt-4o-mini` cannot limit its search to some websites, so the prompt asks for them and Python checks every link. One link from another site, and the answer is not shown. The list is in `backend/config.py`.
3. **Always with links and a warning** that the answer is not from the TNAU page. An answer without a link is not shown.
4. **Never saved in the cache,** because web pages change.

It works in Corrective RAG and in the full pipeline. OpenAI charges extra for each web search, and the cost on the screen does not include it.

## Saving tokens: the cache

A finished answer is saved as a file in `data/cache`. If the same question comes again with the same settings, the answer and its scores come from that file, and no LLM is called.

- **Same** means the same words and the same settings. Capital letters, extra spaces and a "?" at the end don't matter.
- **Similar questions are not reused.** The subsidy for an SC farmer and for other farmers are different amounts, so a "close enough" answer could be wrong.
- **Changed data or prompts?** Old answers are not used any more.
- **Problem answers are not saved:** when the graph was down, a fallback LLM was used, or Self RAG was not happy.

You can empty the cache with "Clear cache" on the left side. The Logs page shows the tokens it saved. The scorecard never uses the cache.

## If OpenAI fails: the fallback LLM

Under "More settings" you can choose Groq or Google Gemini as a spare. The default is "None". The spare can take over only if `GROQ_API_KEY` or `GEMINI_API_KEY` is in `.env`. Without the key OpenAI still answers as usual, and if OpenAI fails, the screen says which key is missing. The names of the models are in `backend/config.py`.

- It is asked only when OpenAI does not answer, and the screen tells the user.
- FAISS search needs OpenAI for its vectors, so then only BM25 and the Knowledge Graph are searched. That is why the fallback does not work with Basic RAG.
- We tested it with a stand-in LLM, not with real Gemini or Groq keys.

## "What are all the schemes?"

A search returns only the best K schemes, so it can never give the full list. For this plain question Python reads all names from `schemes.md`. The list is always complete and costs no RAG tokens.

## Evals

**Live score:** each answer on the screen gets two DeepEval scores from 0 to 1.

| Score | Question it answers |
|---|---|
| Faithfulness | Is every fact in the answer written in our schemes? |
| Answer relevancy | Does the answer give what the farmer asked? |

**Scorecard:** `evaluation/run_evals.py` asks 15 test questions to each RAG type. Besides the two DeepEval scores, Python checks three things for free: did we find the right scheme, are the right numbers in the answer, and does it leave out schemes that don't fit? The questions cover English, Tamil, Tanglish, table cells, the state filter, links between facts, and a scheme that is not in our data.

```bash
python3.12 evaluation/run_evals.py --limit 2      # a quick try
python3.12 evaluation/run_evals.py                # Basic, Hybrid and Full pipeline
python3.12 evaluation/run_evals.py --all          # all 6 RAG types
```

### Where the RAG types differ

11 questions were answered correctly by all three. These 4 were not:

| Question | Basic | Hybrid | Full pipeline |
|---|---|---|---|
| nel payir kadan venum (loan, Tanglish) | ❌ Wrote about a seed subsidy | 🟡 Crop Loan, but with 3 schemes that don't fit | ✅ Crop Loan only |
| நெல் பயிர் கடன் வேண்டும் (loan, Tamil) | ❌ Wrote about a seed subsidy | 🟡 Crop Loan, but with 2 schemes that don't fit | ✅ Crop Loan only |
| payir azhinja kaasu kidaikuma (crop destroyed) | ❌ Scheme not found by FAISS | ✅ The graph found it | ✅ |
| Subsidy for a farm pond on my own patta land | ❌ Scheme not found | ❌ Scheme found, but the LLM said "could not find" | ✅ 90% |

- **The graph improved 3 of Basic's 4 mistakes.** It fixed the crop damage question, and brought Crop Loan into both loan answers.
- **Corrective RAG cleaned up the loan answers.** It removed the schemes that only share a topic with the question, before the answer was written.
- **We found a gap in our own test.** At first we checked only the scheme and the facts, and Hybrid got 14 of 15. Then we read a loan answer in the app: it had the right fact, but also the paddy price and a storage loan. So we added the "no extra schemes" check. DeepEval had given that same answer 1.00 for both scores.
- **The farm pond shows what Fusion and Corrective add.** In Hybrid only the graph found the right scheme, and the LLM missed it among the others. In the full pipeline, the extra questions of Fusion made FAISS find it too, so it moved to the top. Then Corrective removed all the other schemes, and the answer was correct.
- **Better answers cost more.** The full pipeline used about 3.5 times the tokens and 3 times the time of Basic RAG. Hybrid is the cheaper choice.

**Limits of this test:** 15 questions is a small set, and we used some of them while building the prompts. So these marks may be a little too good. New questions from real farmers would be a fairer test.

### How far to trust DeepEval

DeepEval uses an LLM as the judge, so its scores are a good hint and not a proof. A real example: for the 5 HP pumpset question the answer was correct (Rs.6000 or 50%, whichever is less, with the officer), but it got this:

| Score | Mark | The judge's reason, in short |
|---|---|---|
| Faithfulness | 0.75 | It said the AED officer is not in the source. But AED is the Agricultural Engineering Department, which is in the source |
| Answer relevancy | 0.60 (below the pass mark of 0.7) | The officer's contact was not asked for |

We keep the officer in the answer, because a farmer needs to know whom to meet. This is why the scorecard also has the three marks checked by Python.

## Run with Docker

You need Docker Desktop and an OpenAI API key with billing enabled.

```bash
git clone https://github.com/manigandan18/vayal-vazhi-hybrid-rag.git
cd vayal-vazhi-hybrid-rag
cp .env.example .env        # then put your OpenAI key in .env
docker compose up --build
```

Open http://localhost:8501. The first start takes longer, because it downloads the images, builds the FAISS store and fills the graph. Neo4j runs in its own container, so no Aura account is needed.

| Address | What it is |
|---|---|
| http://localhost:8501 | The chatbot |
| http://localhost:8000/docs | The API test page |
| http://localhost:7474 | Neo4j Browser (user `neo4j`, password `paddy-schemes`) |

To run the scorecard in Docker: `docker compose exec backend python ../evaluation/run_evals.py`

To stop: `docker compose down`. Adding `-v` also deletes the graph, the vectors, the cache and the logs.

## Run without Docker

You need Python 3.12 and a Neo4j database, such as a free Neo4j Aura instance (it can pause when unused). Fill in the `NEO4J_` lines in `.env`.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt -r frontend/requirements.txt
```

Prepare the data, once:

```bash
cd backend
python3.12 -m ingestion.scrape_schemes
python3.12 -m ingestion.build_vectors
python3.12 -m ingestion.build_graph
python3.12 check_setup.py
```

`scheme_facts.json` is already in the project. To make it again with the LLM, run `python3.12 -m ingestion.extract_facts` before `build_graph`.

Start the API from the `backend` folder:

```bash
uvicorn main:app --port 8000
```

In a second terminal, start the screen from the project folder:

```bash
streamlit run frontend/app.py
```

## Settings you can change

In `backend/config.py`. K and temperature are also sliders on the screen.

| Setting | Default | Meaning |
|---|---|---|
| `DEFAULT_K` | 4 | How many schemes to read for one answer |
| `DEFAULT_TEMPERATURE` | 0 | How freely the LLM writes. 0 is factual |

## Good to know

- **If Neo4j is not reachable,** the app shows a warning and answers with FAISS and BM25.
- **Logs** stay on your computer in `data/logs`. They contain the questions people typed.
- **Cost** on the screen is an estimate from the token count. The guardrail call, the embeddings and the DeepEval scoring are not included.
- **LangSmith:** every `@log_step` is also wrapped with LangSmith's `@traceable`. It is off by default. Set `LANGSMITH_TRACING=true` and add your key in `.env` to see the same steps there.
