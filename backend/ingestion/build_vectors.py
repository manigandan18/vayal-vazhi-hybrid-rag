# STEP 2 AND 3 OF THE PROJECT: clean file -> chunks -> numbers -> FAISS
#
# INPUT : data/processed/schemes.md
# OUTPUT: data/faiss_index  (our saved vector database)
#
# Run from the backend folder:  python3.12 -m ingestion.build_vectors

from langchain_community.vectorstores import FAISS                # stores and searches numbers
from langchain_openai import OpenAIEmbeddings                     # turns text into numbers
from langchain_text_splitters import MarkdownHeaderTextSplitter   # cuts the file at headings

from config import EMBEDDING_MODEL, FAISS_DIR, SCHEMES_FILE


# ================= PART 1: READ THE FILE =================

text = SCHEMES_FILE.read_text(encoding="utf-8")


# ================= PART 2: CUT IT INTO CHUNKS =================

headings = [("#", "state"), ("##", "scheme")]        # what each heading means
splitter = MarkdownHeaderTextSplitter(headings)
chunks = splitter.split_text(text)                   # one scheme = one chunk
print("Chunks:", len(chunks))


# ================= PART 3: PUT THE LABELS BACK INTO THE TEXT =================
# Cutting moved the state and scheme name into metadata.
# OpenAI only sees page_content, so we write the names there too

for chunk in chunks:
    state = chunk.metadata["state"]
    scheme = chunk.metadata["scheme"]
    chunk.page_content = "State: " + state + "\nScheme: " + scheme + "\n" + chunk.page_content

print("\nExample chunk:")
print(chunks[25].page_content)


# ================= PART 4: TURN CHUNKS INTO NUMBERS AND STORE IN FAISS =================

embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL)

# This one line does two jobs:
#   1. sends the 33 texts to OpenAI and gets their numbers back
#   2. stores the numbers, the text and the labels together in FAISS
store = FAISS.from_documents(chunks, embeddings)


# ================= PART 5: SAVE TO THE DISK =================
# Saved once, so we don't pay OpenAI again each time the app starts

store.save_local(str(FAISS_DIR))
print("\nSaved vectors    :", store.index.ntotal)     # how many chunks are stored
print("Numbers in each  :", store.index.d)            # 1536 for this model