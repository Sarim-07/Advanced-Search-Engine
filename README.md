# CRAFTSCOPE — Advanced Search Engine

<p align="center">
  <strong>Your Knowledge. Your Workshop.</strong>
</p>

<p align="center">
  An intelligent search engine designed to help users discover DIY solutions, techniques, and practical knowledge.
</p>

<p align="center">
  <a href="https://advanced-search-engine-ucej.onrender.com/index.html">🌐 Live Demo</a> •
  <a href="https://github.com/Sarim-07/Advanced-Search-Engine">💻 GitHub Repository</a>
</p>

---

## 📌 About the Project

**CRAFTSCOPE** is an Advanced Search Engine developed as a Data Structures and Algorithms (CS-250) semester project. The system is designed to retrieve relevant information from a large collection of DIY (Do-It-Yourself) discussions and answers using advanced information retrieval techniques.

Unlike traditional keyword-based search engines, CRAFTSCOPE combines multiple search approaches, including **Inverted Indexing, BM25F Ranking, Semantic Search, and Hybrid Search**, to deliver relevant and meaningful results.

The project uses the Stack Exchange DIY dataset to help users explore solutions related to home improvement, woodworking, plumbing, renovation, and other practical topics.

---

## 🚀 Live Deployment

**Try CRAFTSCOPE here:** [https://advanced-search-engine-ucej.onrender.com/index.html](https://advanced-search-engine-ucej.onrender.com/index.html)

---

## ✨ Key Features

### 1. Advanced Keyword Search
- Retrieves documents using an inverted index.
- Supports single-word and multi-word searches.
- Supports `AND` and `OR` query operations.
- Uses BM25F to rank results according to relevance.

### 2. Semantic Search
- Uses pre-trained GloVe word embeddings.
- Represents queries and documents as numerical vectors.
- Calculates cosine similarity to identify semantically related content.
- Retrieves relevant results even when exact query words do not match.

### 3. Hybrid Search
- Combines keyword-based and semantic search results.
- Uses Reciprocal Rank Fusion (RRF) to merge rankings.
- Provides a balanced approach to retrieving relevant documents.

### 4. Intelligent Ranking
- Implements BM25F for multi-field document ranking.
- Considers title, tags, body, and answers.
- Includes position-based boosting.
- Uses document metadata such as question score, views, and answer count to improve ranking.

### 5. Search Autocomplete
- Provides suggestions while users enter search queries.
- Uses vocabulary from the lexicon.
- Learns patterns from question titles.
- Incorporates previously submitted search queries.

### 6. Efficient Data Retrieval
- Uses a lexicon to map words to unique Word IDs.
- Implements forward and inverted indexes.
- Divides the inverted index into four balanced barrels.
- Uses byte offsets for efficient document retrieval.

### 7. Interactive Web Interface
- Dedicated search homepage and results interface.
- Search mode selection.
- Ranked search result cards.
- Search suggestions and pagination.
- Loading, empty-result, and error states.
- Additional content exploration features.

---

## 🧠 Technologies & Concepts

| Technology / Concept | Purpose |
| ---------------------- | -------------------------------------------- |
| Python | Backend and search engine implementation |
| FastAPI | Backend API framework |
| Uvicorn | ASGI server |
| NumPy | Numerical operations and vector calculations |
| GloVe | Word embeddings for semantic search |
| BM25F | Multi-field relevance ranking |
| Inverted Index | Efficient document searching |
| Reciprocal Rank Fusion | Combining search rankings |
| HTML, CSS, JavaScript | Frontend interface |
| Docker | Application containerization |
| Render | Application deployment |

---

## 🏗️ System Architecture

The project follows a modular architecture consisting of the following major components:

1. **Data Processing:** Processes the DIY dataset and prepares documents for indexing.
2. **Lexicon:** Assigns unique Word IDs to terms and maintains document frequency information.
3. **Forward Index:** Stores term frequencies and word occurrences across document fields.
4. **Inverted Index:** Maps words to the documents containing them.
5. **Barrel System:** Organizes the inverted index into four balanced files.
6. **Ranking Engine:** Calculates document relevance using BM25F and additional ranking boosts.
7. **Semantic Engine:** Generates document vectors using GloVe embeddings.
8. **Hybrid Search:** Combines keyword and semantic rankings using RRF.
9. **Autocomplete:** Generates search suggestions.
10. **API and Frontend:** Connects the search engine to the interactive web interface.

---

## 📂 Project Structure

```text
Advanced-Search-Engine/
│
├── data/
│   └── sample/
│
├── docs/
├── frontend/
├── src/
├── tests/
│
├── Dockerfile
├── render.yaml
├── requirements.txt
├── parser.py
└── README.md
```

**Directory Overview**
- `data/` — Dataset samples and generated indexing data.
- `docs/` — Project documentation and explanations.
- `frontend/` — CRAFTSCOPE web interface and API integration.
- `src/` — Core search engine implementation and indexing modules.
- `tests/` — Unit tests for the project.
- `Dockerfile` — Configuration for containerized deployment.
- `render.yaml` — Render deployment configuration.

---

## ⚙️ Local Installation & Setup

### Prerequisites
- Python 3.8 or later
- pip
- Git

### Step 1: Clone the Repository
```bash
git clone https://github.com/Sarim-07/Advanced-Search-Engine.git
```

### Step 2: Navigate to the Project
```bash
cd Advanced-Search-Engine
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Prepare the Dataset and Index
```bash
python -m src.setup_data
```
*This prepares the required dataset and search index files.*

### Step 5: Run the Application
```bash
uvicorn src.api:app_factory --factory
```

### Step 6: Open the Application
Visit:
```text
http://localhost:8000
```

---

## 🧪 Running Tests

Run the project's unit tests using:
```bash
python -m unittest discover -s tests -t .
```

---

## 📊 Search Algorithms

| Algorithm | Description |
| ---------------------- | --------------------------------------------------------------------------- |
| Inverted Index | Maps search terms to their corresponding documents. |
| BM25F | Calculates relevance across multiple document fields. |
| Cosine Similarity | Measures similarity between query and document vectors. |
| GloVe Embeddings | Captures semantic relationships between words. |
| Reciprocal Rank Fusion | Combines results from multiple search methods. |
| Autocomplete | Suggests relevant queries based on available vocabulary and search history. |

---

## 🌐 Deployment

The application is deployed using **Render** with Docker-based configuration. The deployment automatically prepares the search data and indexing pipeline.

**Live Application:** [https://advanced-search-engine-ucej.onrender.com/index.html](https://advanced-search-engine-ucej.onrender.com/index.html)

---

## ⚠️ Deployment Notes

- The deployed application uses a limited dataset of 10k records to manage resource consumption.
- The application allows content submissions without authentication when the corresponding deployment setting is enabled.
- Newly added content is temporary and may be lost when the server restarts.

---

## 🎯 Project Objectives

- Understand and implement fundamental data structures used in search engines.
- Develop an efficient information retrieval system.
- Explore keyword-based and semantic search techniques.
- Implement advanced document ranking algorithms.
- Combine multiple search approaches to improve retrieval relevance.
- Develop and deploy a functional web-based search application.

---

## 👥 Contributors

-Aliza Batool

-Muhhammad Faizan Asif

-Sarim Farooq

---

## 📄 Dataset & Credits

The project uses the Stack Exchange DIY dataset. Dataset content is distributed under the Creative Commons Attribution-ShareAlike (CC BY-SA) license. Please refer to Stack Exchange's licensing terms for attribution and reuse requirements.

---

<p align="center">
  <strong>CRAFTSCOPE — Search. Learn. Build.</strong>
  <br>
  Built for the curious and the hands-on.
</p>
