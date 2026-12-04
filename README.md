# Policy QA
### Semantic Retrieval for Healthcare Policy Documents

Policy QA is a self-initiated project exploring how users can retrieve relevant information from lengthy healthcare policy documents using natural-language queries.

The project implements a document-processing and semantic retrieval pipeline using PDF text extraction, chunking, dense embeddings, and vector-based similarity search. It currently focuses on retrieving relevant passages; LLM-based answer generation is planned as the next stage.

## Project Overview

Healthcare policy documents can be lengthy and difficult to navigate. This project explores a retrieval-based approach to finding relevant information without manually searching through entire documents.

The current implementation uses the *Medicare & You* handbook as its source document.

## Architecture

The pipeline consists of the following stages:

1. **PDF Extraction:** Extracts text page by page using PyMuPDF and stores page-level metadata.
2. **Extraction Analysis:** Inspects extracted text for issues such as blank pages, low-text pages, and repeated content.
3. **Text Chunking:** Splits extracted text into manageable, page-local chunks while preserving source-page references and character offsets.
4. **Embedding Generation:** Generates dense vector embeddings using `BAAI/bge-small-en-v1.5` through FastEmbed.
5. **Semantic Search:** Embeds user queries and retrieves relevant passages using cosine similarity.
6. **Retrieval Evaluation:** Measures retrieval performance against a manually curated question set.

## Technical Details

| Component | Implementation |
|---|---|
| Language | Python |
| PDF extraction | PyMuPDF |
| Embedding model | BAAI/bge-small-en-v1.5 |
| Embedding library | FastEmbed |
| Embedding dimension | 384 |
| Chunk size | 1,000 characters |
| Chunk overlap | 150 characters |
| Retrieval | Cosine similarity |
| Evaluation | Recall@K, Mean Reciprocal Rank (MRR) |

The baseline chunking configuration uses 1,000-character chunks with 150-character overlap. Two oversized chunks were further split to stay within the embedding model's token limit.

## Evaluation

Retrieval was evaluated using 25 manually curated questions covering:

- Direct factual queries
- Paraphrased questions
- Eligibility
- Costs and coverage
- Procedures and rights

**Baseline evaluation results:**

| Metric | Score |
|---|---:|
| Recall@1 | 0.40 |
| Recall@3 | 0.92 |
| Recall@5 | 1.00 |
| MRR | 0.647 |

Recall@K measures whether a relevant source page appears among the top K retrieved results. MRR measures how highly the first relevant result is ranked.

These results reflect the current retrieval evaluation set, not answer-generation accuracy or real-world performance.

## Project Structure

```text
policy-qa/
├── data/
│   ├── pdfs/
│   ├── extracted/
│   ├── chunks/
│   └── embeddings/
├── src/
│   ├── extract.py
│   ├── analyze_extraction.py
│   ├── chunk.py
│   ├── embed.py
│   ├── search.py
│   ├── evaluate.py
│   └── validate_questions.py
├── evals/
│   ├── questions.json
│   └── results/
├── notes.md
├── requirements.txt
└── README.md
```

## Running Semantic Search

After setting up the project dependencies and generating the embeddings, run:

```bash
python src/search.py "How much is the Medicare Part B deductible?"
```

The search returns the most relevant passages along with their source-page numbers and similarity scores.

Similarity scores indicate relative relevance; they are not calibrated probabilities.

## Current Limitations

- The project currently implements semantic retrieval, not complete question answering.
- LLM-based answer generation and source-cited responses have not yet been implemented.
- Evaluation uses a manually curated set of 25 questions and is not an independent held-out benchmark.
- The system is a learning prototype and is not deployed or used by external users.

## Future Work

- Integrate an LLM to generate answers grounded in retrieved passages.
- Provide verifiable source-page citations in generated answers.
- Evaluate answer correctness, faithfulness, and citation accuracy.
- Explore alternative chunking and retrieval strategies.
- Build a simple interface for interacting with the system.

## Motivation

This project is part of my hands-on exploration of document AI, information retrieval, and LLM engineering. The goal is to understand and build the components of a retrieval-augmented generation (RAG) system incrementally.
