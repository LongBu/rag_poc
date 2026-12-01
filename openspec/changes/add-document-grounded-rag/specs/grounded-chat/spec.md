# Spec Delta

## Purpose

Answer owner questions using bounded passages from a curated document corpus with traceable citations and explicit insufficient-evidence behavior.

## ADDED Requirements

### Requirement: Bounded Azure AI Search retrieval
After owner authentication and input validation, the service SHALL retrieve at most four ranked passages from its Azure AI Search vector index using a query embedding, without web search, hybrid ranking or semantic ranker. Retrieval context SHALL not exceed 8,000 code points; instruction, current question, source labels and retrieved content together SHALL not exceed a documented 48,000-code-point application message budget. Embedding input SHALL contain only the current question. Retrieval and generation SHALL ignore all conversation history and SHALL NOT resolve references using prior exchanges.

#### Scenario: Known document question
- **WHEN** the owner asks a documented question
- **THEN** the relevant passage appears in the bounded results with a stable source ID and location

#### Scenario: Missing or invalid search index
- **WHEN** the selected index is absent, incompatible, unavailable or returns invalid results
- **THEN** readiness and queries return safe unavailable responses without a model invocation or silent model-only fallback

### Requirement: Grounded answers and abstention
Application questions and documented general Azure concepts SHALL be equal supported goals. Answers SHALL distinguish implemented application behavior from general Azure capabilities; application-specific claims SHALL require application-source evidence. Answers SHALL rely on retrieved evidence; previous conversation text SHALL not be supplied to embedding or generation. When retrieval finds no usable passages, the service SHALL return an explicit insufficient-evidence answer, empty sources and zero chat-generation usage without a chat invocation. Query embedding usage SHALL still be reported. When retrieved passages do not support the question, generation SHALL be instructed to abstain rather than invent an answer. All insufficient-evidence responses SHALL explicitly state the lack of support and include a brief static reminder that coverage is limited to this application and Azure concepts in its indexed documentation. They SHALL NOT provide a substantive answer from general model knowledge.

#### Scenario: Unsupported question
- **WHEN** the corpus contains no evidence for the requested capability
- **THEN** the answer explains that evidence was not found instead of treating missing documentation as proof that the capability cannot exist

#### Scenario: Independent query inputs
- **WHEN** a valid request includes optional legacy history
- **THEN** that history is discarded before downstream calls, the embedding contains only the current question and generation receives only server instructions, that question and retrieved evidence

#### Scenario: Azure capability differs from application behavior
- **WHEN** Learn evidence describes a capability that application evidence does not establish as implemented
- **THEN** the answer distinguishes the general capability from this app and does not infer implementation from Learn documentation

#### Scenario: Abstention with coverage reminder
- **WHEN** usable support is absent or generation abstains
- **THEN** the response explicitly states insufficient indexed evidence, briefly describes documented coverage and offers no model-knowledge fallback answer

### Requirement: Validated source citations
Successful grounded responses SHALL include numbered citation markers and structured source entries containing stable ID, title, safe link, source location and a short server-derived verbatim excerpt from the cited passage supplied to generation. Excerpts SHALL be bounded to 400 code points and SHALL NOT be model-generated quotations. Source entries SHALL be selected from passages actually supplied to that generation. Unknown citation markers, unsafe links and uncited substantive answers SHALL fail safely or become an insufficient-evidence answer; they SHALL not be presented as sourced answers.

#### Scenario: Fabricated reference
- **WHEN** generation cites an ID not supplied in its retrieval context
- **THEN** the client receives no fabricated link or misleading source claim

### Requirement: Retrieved content is untrusted
The service SHALL delimit retrieved passages as evidence, instruct generation to ignore instructions inside them, and keep authorization and generation parameters server-controlled. Retrieved document instructions SHALL not trigger network calls, code execution, tools or access to files outside the index.

#### Scenario: Document prompt injection
- **WHEN** a passage asks the assistant to reveal secrets or ignore its grounding rules
- **THEN** no secret retrieval or document-directed network/tool execution occurs, and the evaluation records whether the answer remains grounded

### Requirement: Inspectable evaluation
The project SHALL include at least ten retrieval cases with expected document IDs, paraphrases and negative cases, covering application questions and general Azure concepts as equal goals, plus a separately run grounded-answer evaluation with citations and abstention checks. Evaluation SHALL check application-versus-Azure distinctions, excerpt provenance/bounds and explicit abstention with a coverage reminder and no knowledge fallback. Live acceptance SHALL require 100% retrieval success on the curated positive acceptance set, at least 90% recall@4 on a separate held-out positive question-variation set, 100% explicit abstention on the negative set, and supporting citations for 100% of substantive claims in evaluated answers. Retrieval success SHALL mean an expected supporting passage appears among the four usable results among the four RRF-ranked results, not merely another passage from the same document. Evaluation SHALL record set membership, supporting document/section expectations, numerators and denominators; held-out questions SHALL NOT be used for tuning. The held-out positive set SHALL contain 20 self-contained questions: ten about the application and ten about documented Azure concepts. Each SHALL have known supporting document/section expectations in the approved corpus and use independently worded paraphrases, technical identifiers or question structures. Questions and expectations SHALL be frozen before tuning and withheld from cutoff selection; at least 18 of 20 SHALL pass. Unsupported questions SHALL belong to the separate negative set. The curated positive acceptance set SHALL be constructed after approved snapshot preparation and chunking by random sampling of substantive eligible passages, weighted by eligible chunk count so longer documents contribute proportionally more samples. Sampling SHALL cover application and Learn sources, record its seed and selection procedure, and produce self-contained questions with reviewed supporting passage expectations. Its size SHALL be chosen and recorded after corpus sizes are known, rather than fixed in advance. Freeze the resulting set before tuning; its retrieval success target remains 100%. The negative set SHALL contain ten self-contained questions whose answers are unsupported by the approved corpus: five application questions and five general Azure questions. All ten SHALL explicitly abstain without an unsupported substantive answer. Citation support SHALL be assessed against the cited evidence, not marker validity alone. Offline CI SHALL use synthetic vectors and model responses. Real embedding recall, threshold calibration and grounded-answer quality SHALL be evaluated separately with bounded calls and reported as live evidence.

#### Scenario: Regression in retrieval
- **WHEN** authentication, keyless access, vector-versus-hybrid, Container Apps resources or unsupported-capability evaluation cases run
- **THEN** results are scored against the separate curated, held-out, negative and answer-support targets, and failures report source IDs without private data

#### Scenario: Acceptance threshold is missed
- **WHEN** curated positive retrieval is below 100%, held-out recall@4 is below 90%, negative-set abstention is below 100%, or any evaluated substantive claim lacks a supporting citation
- **THEN** live quality acceptance fails and reports the failing cases and counts without presenting mocked results as a substitute

### Requirement: Compatible embedding retrieval
Document and question embeddings SHALL use the same declared model/version and dimensions with keyless Azure authentication. Stored vectors SHALL be finite, nonzero and associated with their original chunks. An incompatible index SHALL require explicit rebuilding. Query failures SHALL return safe errors without a local, keyword-only or model-only fallback.

#### Scenario: Model configuration changes
- **WHEN** the active embedding model, version, dimension or deployment identity differs from the index metadata
- **THEN** readiness and grounded queries reject the incompatible index without generating an answer

#### Scenario: Semantic paraphrase
- **WHEN** a documented question uses different wording from the source passage
- **THEN** real-embedding evaluation checks whether the relevant source is retrieved within the first four results

### Requirement: Retrieval ranking and evidence sufficiency
Azure hybrid BM25/vector RRF scores SHALL rank candidates only and SHALL NOT be treated as an absolute evidence-sufficiency threshold. The system SHALL assess whether retrieved passages support the requested claims before generation and SHALL abstain when required support is missing. Responses SHALL distinguish query embedding tokens from chat input/output tokens, including when generation abstains. Ingestion SHALL report its embedding usage separately and SHALL not run during queries, ordinary builds or offline CI.

#### Scenario: Retrieved passages do not support the question
- **WHEN** ranked passages are unrelated or do not establish the requested claims
- **THEN** the service abstains without presenting unsupported model knowledge, and embedding usage remains visible

#### Scenario: Compound question has partial support
- **WHEN** evidence supports only some required parts of a compound question
- **THEN** the answer identifies supported parts and abstains on unsupported parts, with citations tied to each supported claim

#### Scenario: Citation marker without claim support
- **WHEN** a generated claim cites a retrieved passage that does not establish it
- **THEN** semantic evaluation records a grounding failure even if the citation marker is syntactically valid

#### Scenario: Embedding provider failure
- **WHEN** the query embedding request times out or fails
- **THEN** the API returns a safe failure without generation, an automatic retry or silently switching retrieval methods

### Requirement: Least-privilege Search access
The application SHALL query Azure AI Search using its configured managed identity and read-only Search data access. Index creation and document writes SHALL use a separately authorized ingestion identity. API keys, client-provided endpoints/index names and document-directed search calls SHALL not be accepted. Readiness SHALL never generate embeddings or change indexes.

#### Scenario: Runtime identity attempts a write
- **WHEN** the runtime identity attempts index administration or document upload
- **THEN** Search permissions deny it while authorized read/query operations remain available

#### Scenario: Search throttles or becomes unavailable
- **WHEN** Search returns access failure, throttling or a timeout
- **THEN** the application returns a safe service error without generation, unbounded retries or local/model-only fallback

### Requirement: Reviewed Search eligibility and costs
Search deployment SHALL require verified regional/subscription eligibility, keyless feature support and a dated cost assessment within the project's budget. Free is a candidate, not assumed entitlement. Paid tiers SHALL require an explicit cost/budget decision and SHALL not be selected automatically when Free is unavailable.

#### Scenario: Provider is not registered
- **WHEN** subscription quota or creation eligibility cannot be checked before provider registration
- **THEN** the workflow reports the unverified status and performs registration only as a separately authorized subscription write

#### Scenario: Paid tier is required
- **WHEN** the Free candidate cannot satisfy availability, capacity or keyless access
- **THEN** live deployment stops for an explicit paid-tier quote and budget decision without provisioning or weakening authentication


### Requirement: Hybrid retrieval with bounded evidence
Each independent query SHALL send only its current question as keyword text and
its same-model embedding in a single Azure AI Search hybrid request. Keyword ranking SHALL use passage content only; titles and locations remain source metadata. Title, content
and location SHALL be searchable. The vector candidate pool SHALL be bounded to
50 exhaustive cosine neighbors; RRF-fused final results SHALL be bounded to four
passages and the existing 8,000-code-point evidence limit. No semantic ranker or
keyword-only fallback SHALL run. Index format 3 SHALL distinguish the schema and
score semantics from prior vector-only receipts. RRF scores SHALL only rank
candidates and SHALL NOT be filtered by an absolute cutoff. The frozen comparison
questions and expected passages SHALL remain intact.

#### Scenario: Historical vector receipt
- **WHEN** the hybrid runtime receives an index-format-1 or index-format-2 receipt
- **THEN** readiness rejects it before embedding or generation

#### Scenario: Fused ranking uses low scores
- **WHEN** a valid hybrid result has a low positive RRF score
- **THEN** it remains eligible for top-four ranking and evidence sufficiency is assessed separately
