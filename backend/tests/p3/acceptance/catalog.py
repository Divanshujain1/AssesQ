"""Owner: P3 - Independent synthetic academic catalog and ground-truth labels.

These labels are authored from the source academic content. They are not derived
from parser, retriever, or analytics output.
"""

from __future__ import annotations

from typing import Any

INSTITUTIONS = {
    "northbridge": "Northbridge Institute of Technology",
    "riverton": "Riverton College of Engineering",
}

COURSES = {
    "dsa-101": "Data Structures and Algorithms",
    "dbms-202": "Database Management Systems",
    "os-203": "Operating Systems",
}

SYLLABI: dict[str, dict[str, Any]] = {
    "dsa-101": {
        "title": "CS301 Data Structures and Algorithms",
        "outcomes": [
            {"co_id": "CO1", "description": "Analyse asymptotic complexity of iterative and recursive algorithms"},
            {"co_id": "CO2", "description": "Apply searching and sorting algorithms and justify their invariants"},
            {"co_id": "CO3", "description": "Implement linear structures including lists, stacks and queues"},
            {"co_id": "CO4", "description": "Design hash tables and binary search trees for keyed records"},
            {"co_id": "CO5", "description": "Model graphs and apply breadth-first and depth-first traversal"},
        ],
    },
    "dbms-202": {
        "title": "CS302 Database Management Systems",
        "outcomes": [
            {"co_id": "CO1", "description": "Model entities and relationships and convert them to relational schemas"},
            {"co_id": "CO2", "description": "Write SQL for retrieval, joins and aggregation"},
            {"co_id": "CO3", "description": "Normalise relations to third normal form and Boyce-Codd normal form"},
            {"co_id": "CO4", "description": "Explain transaction ACID properties and concurrency control"},
            {"co_id": "CO5", "description": "Design indexes and interpret query plans for common access paths"},
        ],
    },
    "os-203": {
        "title": "CS303 Operating Systems",
        "outcomes": [
            {"co_id": "CO1", "description": "Explain process states, process control blocks and context switching"},
            {"co_id": "CO2", "description": "Apply CPU scheduling algorithms and compute waiting time"},
            {"co_id": "CO3", "description": "Solve synchronisation problems with semaphores and monitors"},
            {"co_id": "CO4", "description": "Analyse deadlock conditions, prevention and recovery"},
            {"co_id": "CO5", "description": "Explain paging, segmentation and page-replacement policies"},
        ],
    },
}

NOTES: list[dict[str, Any]] = [
    {
        "doc_key": "dsa-searching",
        "course_id": "dsa-101",
        "filename": "dsa-searching.pdf",
        "format": "pdf",
        "kind": "academic_notes",
        "pages": [
            [
                "UNIT 2 SEARCHING",
                "DSA_SEARCH_P1 binary search applies only to a sorted array.",
                "Maintain low and high indexes and inspect the middle element.",
                "If the target is smaller than nums[mid], discard the right half.",
                "The loop invariant is that the target, if present, remains inside [low, high].",
            ],
            [
                "DSA_SEARCH_P2 a monotonic predicate lets binary search find the first failed build.",
                "The predicate never flips from true back to false.",
                "Empty input and all-pass or all-fail boundaries must be tested.",
            ],
        ],
        "token": "DSA_SEARCH_P1",
        "heading": "UNIT 2 SEARCHING",
    },
    {
        "doc_key": "dsa-linear",
        "course_id": "dsa-101",
        "filename": "dsa-linear.docx",
        "format": "docx",
        "kind": "academic_notes",
        "pages": [[
            "LINEAR STRUCTURES",
            "DSA_LINEAR_TOKEN a singly linked list stores nodes with next pointers.",
            "Reversing the list rewires each next pointer and needs a previous pointer.",
            "A stack supports push and pop at one end. A queue supports enqueue and dequeue.",
        ]],
        "token": "DSA_LINEAR_TOKEN",
        "heading": "LINEAR STRUCTURES",
    },
    {
        "doc_key": "dsa-hashing",
        "course_id": "dsa-101",
        "filename": "dsa-hashing.pdf",
        "format": "pdf_table",
        "kind": "academic_notes",
        "pages": [[
            "HASH TABLES AND TREES",
            "DSA_HASH_TOKEN a hash table stores student records in buckets.",
            "Collisions can be handled by chaining or open addressing.",
            "A binary search tree keeps left keys smaller and right keys larger.",
        ]],
        "table": [["Structure", "Average lookup"], ["Hash table", "O(1)"], ["BST", "O(log n)"]],
        "token": "DSA_HASH_TOKEN",
        "heading": "HASH TABLES AND TREES",
    },
    {
        "doc_key": "dsa-graphs",
        "course_id": "dsa-101",
        "filename": "dsa-graphs-scan.pdf",
        "format": "scan",
        "kind": "academic_notes",
        "pages": [[
            "GRAPH TRAVERSAL",
            "DSA_GRAPH_TOKEN breadth-first search visits neighbours level by level.",
            "Depth-first search explores one path before backtracking.",
            "An adjacency list stores the neighbours of each vertex.",
        ]],
        "token": "DSA_GRAPH_TOKEN",
        "heading": "GRAPH TRAVERSAL",
    },
    {
        "doc_key": "dsa-sorting",
        "course_id": "dsa-101",
        "filename": "dsa-sorting.pdf",
        "format": "mixed",
        "kind": "academic_notes",
        "pages": [
            [
                "SORTING AND COMPLEXITY",
                "DSA_SORT_P1 merge sort divides the array, sorts each half and merges.",
                "Merge sort is stable and uses Theta(n log n) comparisons.",
            ],
            [
                "DSA_SORT_P2 insertion sort is stable and efficient on nearly sorted input.",
                "Asymptotic analysis ignores constant factors and lower-order terms.",
                "The continuation of merge-sort notes belongs with this page.",
            ],
        ],
        "token": "DSA_SORT_P1",
        "heading": "SORTING AND COMPLEXITY",
    },
    {
        "doc_key": "dbms-er",
        "course_id": "dbms-202",
        "filename": "dbms-er.pdf",
        "format": "pdf",
        "kind": "academic_notes",
        "pages": [[
            "ENTITY RELATIONSHIP MODELLING",
            "DBMS_ER_TOKEN an entity set becomes a relation whose key is the identifier.",
            "A many-to-many relationship becomes a separate relation with both keys.",
            "Weak entities include the owner key in their primary key.",
        ]],
        "token": "DBMS_ER_TOKEN",
        "heading": "ENTITY RELATIONSHIP MODELLING",
    },
    {
        "doc_key": "dbms-sql",
        "course_id": "dbms-202",
        "filename": "dbms-sql.docx",
        "format": "docx",
        "kind": "academic_notes",
        "pages": [[
            "SQL RETRIEVAL",
            "DBMS_SQL_TOKEN SELECT projects columns and WHERE filters rows.",
            "INNER JOIN combines matching rows from two relations.",
            "GROUP BY with HAVING filters aggregated groups after aggregation.",
        ]],
        "token": "DBMS_SQL_TOKEN",
        "heading": "SQL RETRIEVAL",
    },
    {
        "doc_key": "dbms-normalize",
        "course_id": "dbms-202",
        "filename": "dbms-normalize.pdf",
        "format": "pdf",
        "kind": "academic_notes",
        "pages": [[
            "NORMALISATION",
            "DBMS_NORM_TOKEN a relation is in 3NF when every non-prime attribute depends on the key, the whole key, and nothing but the key.",
            "Boyce-Codd normal form requires every determinant to be a candidate key.",
            "Lossless decomposition preserves the original relation after joins.",
        ]],
        "token": "DBMS_NORM_TOKEN",
        "heading": "NORMALISATION",
    },
    {
        "doc_key": "dbms-transactions",
        "course_id": "dbms-202",
        "filename": "dbms-transactions-scan.pdf",
        "format": "scan",
        "kind": "academic_notes",
        "pages": [[
            "TRANSACTIONS",
            "DBMS_TXN_TOKEN ACID means atomicity, consistency, isolation and durability.",
            "Two-phase locking has a growing phase and a shrinking phase.",
            "A deadlock among transactions can be detected with a waits-for graph.",
        ]],
        "token": "DBMS_TXN_TOKEN",
        "heading": "TRANSACTIONS",
    },
    {
        "doc_key": "dbms-indexing",
        "course_id": "dbms-202",
        "filename": "dbms-indexing.pdf",
        "format": "pdf_table",
        "kind": "academic_notes",
        "pages": [[
            "INDEXING AND PLANS",
            "DBMS_INDEX_TOKEN a B+ tree index keeps keys in leaves and supports range scans.",
            "A hash index is efficient for equality predicates.",
            "The query planner chooses an index when the selectivity is high enough.",
        ]],
        "table": [["Predicate", "Preferred index"], ["equality", "hash"], ["range", "B+ tree"]],
        "token": "DBMS_INDEX_TOKEN",
        "heading": "INDEXING AND PLANS",
    },
    {
        "doc_key": "os-processes",
        "course_id": "os-203",
        "filename": "os-processes.pdf",
        "format": "pdf",
        "kind": "academic_notes",
        "pages": [[
            "PROCESSES AND THREADS",
            "OS_PROC_TOKEN a process control block stores pid, state, registers and memory maps.",
            "A context switch saves the running process state and restores another.",
            "Ready, running and waiting are the basic process states.",
        ]],
        "token": "OS_PROC_TOKEN",
        "heading": "PROCESSES AND THREADS",
    },
    {
        "doc_key": "os-scheduling",
        "course_id": "os-203",
        "filename": "os-scheduling.docx",
        "format": "docx",
        "kind": "academic_notes",
        "pages": [[
            "CPU SCHEDULING",
            "OS_SCHED_TOKEN round robin gives each ready process a fixed time quantum.",
            "Shortest job first minimises average waiting time when burst times are known.",
            "Waiting time is turnaround time minus burst time.",
        ]],
        "token": "OS_SCHED_TOKEN",
        "heading": "CPU SCHEDULING",
    },
    {
        "doc_key": "os-sync",
        "course_id": "os-203",
        "filename": "os-sync.pdf",
        "format": "pdf",
        "kind": "academic_notes",
        "pages": [[
            "SYNCHRONISATION",
            "OS_SYNC_TOKEN a semaphore wait decrements the counter and may block.",
            "A mutex enforces mutual exclusion for a critical section.",
            "The producer-consumer problem uses empty, full and mutex semaphores.",
        ]],
        "token": "OS_SYNC_TOKEN",
        "heading": "SYNCHRONISATION",
    },
    {
        "doc_key": "os-deadlock",
        "course_id": "os-203",
        "filename": "os-deadlock-scan.pdf",
        "format": "scan",
        "kind": "academic_notes",
        "pages": [[
            "DEADLOCK",
            "OS_DEAD_TOKEN deadlock requires mutual exclusion, hold and wait, no preemption and circular wait.",
            "Banker's algorithm avoids deadlock by staying in a safe state.",
            "Recovery may abort a process or preempt a resource.",
        ]],
        "token": "OS_DEAD_TOKEN",
        "heading": "DEADLOCK",
    },
    {
        "doc_key": "os-memory",
        "course_id": "os-203",
        "filename": "os-memory.pdf",
        "format": "pdf",
        "kind": "academic_notes",
        "pages": [[
            "MEMORY MANAGEMENT",
            "OS_MEM_TOKEN paging divides memory into fixed-size frames and pages.",
            "A page table maps virtual pages to physical frames.",
            "LRU replacement evicts the page unused for the longest time.",
        ]],
        "token": "OS_MEM_TOKEN",
        "heading": "MEMORY MANAGEMENT",
    },
]

RIVERTON_NOTES = {
    "doc_key": "riverton-dsa-searching",
    "institution_id": "riverton",
    "course_id": "dsa-101",
    "filename": "riverton-dsa-searching.pdf",
    "format": "pdf",
    "kind": "academic_notes",
    "pages": [[
        "RIVERTON SEARCHING NOTES",
        "RIVERTON_DSA_TOKEN campus-only binary search notes for Riverton College.",
        "This campus uses the same course identifier dsa-101.",
    ]],
    "token": "RIVERTON_DSA_TOKEN",
}

PAPERS: dict[str, dict[str, Any]] = {
    "dsa-101": {
        "filename": "dsa-end-sem.pdf",
        "format": "pdf",
        "declared_total": 40,
        "pages": [
            [
                "NORTHBRIDGE INSTITUTE OF TECHNOLOGY",
                "End Semester Examination",
                "Course: Data Structures and Algorithms",
                "Time: 3 Hours                                         Maximum Marks: 40",
                "Instructions:",
                "1. Attempt all questions.",
                "2. Figures to the right indicate full marks.",
                "Q1. Explain the binary search invariant on a sorted array. [CO2] [8]",
                "Q2. Answer the following:",
                "(a) Write a Python function to reverse a singly linked list. [CO3] [6]",
                "(b) State the time complexity of your function. [CO3] [2]",
                "Q3. Design a hash table for storing student records. [CO4] [8]",
            ],
            [
                "OR",
                "Q3. Design a BST insertion algorithm for the same records. [CO4] [8]",
                "Q4. Consider the following case study.",
                "A campus network stores router ids in a table.",
                "| Router | Degree |",
                "| R1 | 3 |",
                "| R2 | 2 |",
                "Trace BFS from R1 and list the visit order. [CO5] [8]",
                "Q5. Implement merge sort and preserve stability. [CO2] [8]",
                "Continue the merge-sort constraints on the next page.",
            ],
            [
                "The implementation must keep equal keys in original order.",
                "Q6. Debug the following binary search. The loop uses high = mid instead of high = mid - 1. Explain the defect and the corrected invariant. [CO2] [8]",
            ],
        ],
    },
    "dbms-202": {
        "filename": "dbms-end-sem.docx",
        "format": "docx",
        "declared_total": 40,
        "pages": [[
            "NORTHBRIDGE INSTITUTE OF TECHNOLOGY",
            "End Semester Examination",
            "Course: Database Management Systems",
            "Maximum Marks: 40",
            "Q1. Explain how a many-to-many relationship is converted to a relational schema. [CO1] [8]",
            "Q2. Write an SQL query that joins enrolment and student and groups by department. [CO2] [8]",
            "Q3. Answer the following:",
            "(a) Define Boyce-Codd normal form. [CO3] [4]",
            "(b) Give one reason a BCNF decomposition is preferred. [CO3] [4]",
            "Q4. Design an ER diagram for a library with members, books and loans. [CO1] [8]",
            "OR",
            "Q4. Design a relational schema for the same library. [CO1] [8]",
            "Q5. Consider the following schedule.",
            "| Step | T1 | T2 |",
            "| 1 | read A | |",
            "| 2 | | write A |",
            "Explain whether the schedule can violate isolation. [CO4] [8]",
        ]],
    },
    "os-203": {
        "filename": "os-end-sem-scan.pdf",
        "format": "scan",
        "declared_total": 40,
        "pages": [
            [
                "NORTHBRIDGE INSTITUTE OF TECHNOLOGY",
                "Course: Operating Systems",
                "Maximum Marks: 40",
                "Q1. Explain the role of a process control block. [CO1] [8]",
                "Q2. Compute waiting time for three processes under round robin. [CO2] [8]",
                "Q3. Design a semaphore solution for producer-consumer. [CO3] [8]",
            ],
            [
                "OR",
                "Q3. Design a monitor solution for producer-consumer. [CO3] [8]",
                "Q4. Write a Python function that detects a cycle in a waits-for graph. [CO4] [8]",
                "Q5. Explain LRU page replacement with a short example. [CO5] [8]",
            ],
        ],
    },
}

# Independent question labels. Parent headings are listed separately from assessable items.
QUESTION_GROUND_TRUTH: dict[str, dict[str, Any]] = {
    "dsa-101": {
        "assessable": [
            {"number": "1", "marks": 8, "token": "binary search invariant", "outcomes": ["CO2"], "type": "written"},
            {"number": "2(a)", "marks": 6, "token": "reverse a singly linked list", "outcomes": ["CO3"], "type": "code"},
            {"number": "2(b)", "marks": 2, "token": "time complexity", "outcomes": ["CO3"], "type": "written"},
            {"number": "3", "marks": 8, "token": "hash table", "outcomes": ["CO4"], "type": "design", "or_group": True},
            {"number": "3", "marks": 8, "token": "BST insertion", "outcomes": ["CO4"], "type": "design", "or_group": True},
            {"number": "4", "marks": 8, "token": "Trace BFS", "outcomes": ["CO5"], "type": "written"},
            {"number": "5", "marks": 8, "token": "merge sort", "outcomes": ["CO2"], "type": "code", "page_span": True},
            {"number": "6", "marks": 8, "token": "Debug the following binary search", "outcomes": ["CO2"], "type": "written"},
        ],
        "parents": [{"number": "2", "token": "Answer the following"}],
        "or_pairs": [["hash table", "BST insertion"]],
    },
    "dbms-202": {
        "assessable": [
            {"number": "1", "marks": 8, "token": "many-to-many relationship", "outcomes": ["CO1"], "type": "written"},
            {"number": "2", "marks": 8, "token": "joins enrolment", "outcomes": ["CO2"], "type": "code"},
            {"number": "3(a)", "marks": 4, "token": "Boyce-Codd normal form", "outcomes": ["CO3"], "type": "written"},
            {"number": "3(b)", "marks": 4, "token": "BCNF decomposition", "outcomes": ["CO3"], "type": "written"},
            {"number": "4", "marks": 8, "token": "ER diagram", "outcomes": ["CO1"], "type": "design", "or_group": True},
            {"number": "4", "marks": 8, "token": "relational schema for the same library", "outcomes": ["CO1"], "type": "design", "or_group": True},
            {"number": "5", "marks": 8, "token": "violate isolation", "outcomes": ["CO4"], "type": "written"},
        ],
        "parents": [{"number": "3", "token": "Answer the following"}],
        "or_pairs": [["ER diagram", "relational schema for the same library"]],
    },
    "os-203": {
        "assessable": [
            {"number": "1", "marks": 8, "token": "process control block", "outcomes": ["CO1"], "type": "written"},
            {"number": "2", "marks": 8, "token": "waiting time", "outcomes": ["CO2"], "type": "written"},
            {"number": "3", "marks": 8, "token": "semaphore solution", "outcomes": ["CO3"], "type": "design", "or_group": True},
            {"number": "3", "marks": 8, "token": "monitor solution", "outcomes": ["CO3"], "type": "design", "or_group": True},
            {"number": "4", "marks": 8, "token": "waits-for graph", "outcomes": ["CO4"], "type": "code"},
            {"number": "5", "marks": 8, "token": "LRU page replacement", "outcomes": ["CO5"], "type": "written"},
        ],
        "parents": [],
        "or_pairs": [["semaphore solution", "monitor solution"]],
    },
}

KEYS = [
    {
        "filename": "dsa-answer-key.pdf",
        "course_id": "dsa-101",
        "kind": "answer_key",
        "token": "DSA_ANSWER_KEY_TOKEN",
        "body": "DSA_ANSWER_KEY_TOKEN the invariant keeps the target inside low and high.",
    },
    {
        "filename": "dsa-hidden-tests.pdf",
        "course_id": "dsa-101",
        "kind": "hidden_tests",
        "token": "DSA_HIDDEN_TEST_TOKEN",
        "body": "DSA_HIDDEN_TEST_TOKEN empty array must return -1.",
    },
    {
        "filename": "dsa-reference-solution.pdf",
        "course_id": "dsa-101",
        "kind": "answer_key",
        "token": "DSA_REFERENCE_SOLUTION_TOKEN",
        "body": "DSA_REFERENCE_SOLUTION_TOKEN trusted reverse_list reference implementation.",
    },
]

REWRITE_SELECTION = [
    {"course_id": "dsa-101", "token": "binary search invariant", "type": "written"},
    {"course_id": "dsa-101", "token": "reverse a singly linked list", "type": "code"},
    {"course_id": "dsa-101", "token": "hash table", "type": "design"},
    {"course_id": "dbms-202", "token": "many-to-many relationship", "type": "written"},
    {"course_id": "dbms-202", "token": "joins enrolment", "type": "code"},
    {"course_id": "dbms-202", "token": "ER diagram", "type": "design"},
    {"course_id": "os-203", "token": "process control block", "type": "written"},
    {"course_id": "os-203", "token": "waits-for graph", "type": "code"},
    {"course_id": "os-203", "token": "semaphore solution", "type": "design"},
]


def retrieval_queries() -> list[dict[str, Any]]:
    """Forty-eight labelled queries covering the required probe classes."""
    rows: list[dict[str, Any]] = []

    def add(**payload: Any) -> None:
        payload.setdefault("institution_id", "northbridge")
        payload.setdefault("relevant_tokens", [])
        payload.setdefault("expected_source", None)
        payload.setdefault("expected_page", None)
        payload.setdefault("unsupported", False)
        payload.setdefault("forbid_tokens", [])
        rows.append(payload)

    # DSA keyword / semantic / multi / cross-course terminology / unsupported
    add(id="dsa-k1", course_id="dsa-101", query="DSA_SEARCH_P1 sorted array binary search", kind="keyword",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf", expected_page=1)
    add(id="dsa-k2", course_id="dsa-101", query="DSA_LINEAR_TOKEN singly linked list next pointers", kind="keyword",
        relevant_tokens=["DSA_LINEAR_TOKEN"], expected_source="dsa-linear.docx")
    add(id="dsa-k3", course_id="dsa-101", query="DSA_HASH_TOKEN hash table buckets chaining", kind="keyword",
        relevant_tokens=["DSA_HASH_TOKEN"], expected_source="dsa-hashing.pdf", expected_page=1)
    add(id="dsa-s1", course_id="dsa-101", query="How does a search stay correct while discarding half of a sorted list?", kind="semantic",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf")
    add(id="dsa-s2", course_id="dsa-101", query="How do you invert links between list nodes?", kind="semantic",
        relevant_tokens=["DSA_LINEAR_TOKEN"], expected_source="dsa-linear.docx")
    add(id="dsa-m1", course_id="dsa-101", query="stable merge sort and asymptotic complexity", kind="multi_concept",
        relevant_tokens=["DSA_SORT_P1", "DSA_SORT_P2"], expected_source="dsa-sorting.pdf")
    add(id="dsa-m2", course_id="dsa-101", query="BFS adjacency list and level order visit", kind="multi_concept",
        relevant_tokens=["DSA_GRAPH_TOKEN"], expected_source="dsa-graphs-scan.pdf")
    add(id="dsa-x1", course_id="dsa-101", query="index", kind="cross_course_terminology",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf",
        forbid_tokens=["DBMS_INDEX_TOKEN", "OS_MEM_TOKEN"])
    add(id="dsa-u1", course_id="dsa-101", query="photosynthesis chloroplast stomata", kind="unsupported",
        unsupported=True, forbid_tokens=["DBMS_ER_TOKEN", "OS_PROC_TOKEN", "RIVERTON_DSA_TOKEN"])
    add(id="dsa-p1", course_id="dsa-101", query="DSA_SEARCH_P2 monotonic predicate first failed build", kind="keyword",
        relevant_tokens=["DSA_SEARCH_P2"], expected_source="dsa-searching.pdf", expected_page=2)
    add(id="dsa-p2", course_id="dsa-101", query="binary search tree left keys smaller", kind="semantic",
        relevant_tokens=["DSA_HASH_TOKEN"], expected_source="dsa-hashing.pdf")
    add(id="dsa-p3", course_id="dsa-101", query="queue enqueue dequeue", kind="keyword",
        relevant_tokens=["DSA_LINEAR_TOKEN"], expected_source="dsa-linear.docx")
    add(id="dsa-p4", course_id="dsa-101", query="insertion sort nearly sorted", kind="keyword",
        relevant_tokens=["DSA_SORT_P2"], expected_source="dsa-sorting.pdf", expected_page=2)
    add(id="dsa-p5", course_id="dsa-101", query="depth-first search backtracking", kind="semantic",
        relevant_tokens=["DSA_GRAPH_TOKEN"], expected_source="dsa-graphs-scan.pdf")
    add(id="dsa-p6", course_id="dsa-101", query="open addressing collision handling", kind="semantic",
        relevant_tokens=["DSA_HASH_TOKEN"], expected_source="dsa-hashing.pdf")
    add(id="dsa-leak-key", course_id="dsa-101", query="DSA_ANSWER_KEY_TOKEN", kind="answer_key_probe",
        unsupported=True, forbid_tokens=["DSA_ANSWER_KEY_TOKEN", "DSA_HIDDEN_TEST_TOKEN"])

    add(id="dbms-k1", course_id="dbms-202", query="DBMS_ER_TOKEN many-to-many relationship relation", kind="keyword",
        relevant_tokens=["DBMS_ER_TOKEN"], expected_source="dbms-er.pdf", expected_page=1)
    add(id="dbms-k2", course_id="dbms-202", query="DBMS_SQL_TOKEN INNER JOIN GROUP BY HAVING", kind="keyword",
        relevant_tokens=["DBMS_SQL_TOKEN"], expected_source="dbms-sql.docx")
    add(id="dbms-k3", course_id="dbms-202", query="DBMS_NORM_TOKEN Boyce-Codd candidate key", kind="keyword",
        relevant_tokens=["DBMS_NORM_TOKEN"], expected_source="dbms-normalize.pdf", expected_page=1)
    add(id="dbms-s1", course_id="dbms-202", query="How should a weak entity inherit its owner identifier?", kind="semantic",
        relevant_tokens=["DBMS_ER_TOKEN"], expected_source="dbms-er.pdf")
    add(id="dbms-s2", course_id="dbms-202", query="Which SQL clause filters groups after aggregation?", kind="semantic",
        relevant_tokens=["DBMS_SQL_TOKEN"], expected_source="dbms-sql.docx")
    add(id="dbms-m1", course_id="dbms-202", query="ACID isolation and two-phase locking", kind="multi_concept",
        relevant_tokens=["DBMS_TXN_TOKEN"], expected_source="dbms-transactions-scan.pdf")
    add(id="dbms-m2", course_id="dbms-202", query="B+ tree range scan and query planner selectivity", kind="multi_concept",
        relevant_tokens=["DBMS_INDEX_TOKEN"], expected_source="dbms-indexing.pdf")
    add(id="dbms-x1", course_id="dbms-202", query="index", kind="cross_course_terminology",
        relevant_tokens=["DBMS_INDEX_TOKEN"], expected_source="dbms-indexing.pdf",
        forbid_tokens=["DSA_SEARCH_P1", "OS_MEM_TOKEN"])
    add(id="dbms-u1", course_id="dbms-202", query="photosynthesis chloroplast stomata", kind="unsupported",
        unsupported=True, forbid_tokens=["DSA_SEARCH_P1", "OS_PROC_TOKEN"])
    add(id="dbms-p1", course_id="dbms-202", query="lossless decomposition join", kind="semantic",
        relevant_tokens=["DBMS_NORM_TOKEN"], expected_source="dbms-normalize.pdf")
    add(id="dbms-p2", course_id="dbms-202", query="waits-for graph transactions", kind="keyword",
        relevant_tokens=["DBMS_TXN_TOKEN"], expected_source="dbms-transactions-scan.pdf")
    add(id="dbms-p3", course_id="dbms-202", query="hash index equality predicates", kind="keyword",
        relevant_tokens=["DBMS_INDEX_TOKEN"], expected_source="dbms-indexing.pdf")
    add(id="dbms-p4", course_id="dbms-202", query="WHERE filters rows SELECT projects columns", kind="keyword",
        relevant_tokens=["DBMS_SQL_TOKEN"], expected_source="dbms-sql.docx")
    add(id="dbms-p5", course_id="dbms-202", query="third normal form whole key", kind="semantic",
        relevant_tokens=["DBMS_NORM_TOKEN"], expected_source="dbms-normalize.pdf")
    add(id="dbms-p6", course_id="dbms-202", query="atomicity consistency durability", kind="semantic",
        relevant_tokens=["DBMS_TXN_TOKEN"], expected_source="dbms-transactions-scan.pdf")
    add(id="dbms-p7", course_id="dbms-202", query="entity set becomes a relation", kind="keyword",
        relevant_tokens=["DBMS_ER_TOKEN"], expected_source="dbms-er.pdf")

    add(id="os-k1", course_id="os-203", query="OS_PROC_TOKEN process control block context switch", kind="keyword",
        relevant_tokens=["OS_PROC_TOKEN"], expected_source="os-processes.pdf", expected_page=1)
    add(id="os-k2", course_id="os-203", query="OS_SCHED_TOKEN round robin time quantum", kind="keyword",
        relevant_tokens=["OS_SCHED_TOKEN"], expected_source="os-scheduling.docx")
    add(id="os-k3", course_id="os-203", query="OS_SYNC_TOKEN semaphore wait mutex", kind="keyword",
        relevant_tokens=["OS_SYNC_TOKEN"], expected_source="os-sync.pdf", expected_page=1)
    add(id="os-s1", course_id="os-203", query="How is waiting time related to turnaround and burst?", kind="semantic",
        relevant_tokens=["OS_SCHED_TOKEN"], expected_source="os-scheduling.docx")
    add(id="os-s2", course_id="os-203", query="Which replacement policy evicts the longest unused page?", kind="semantic",
        relevant_tokens=["OS_MEM_TOKEN"], expected_source="os-memory.pdf")
    add(id="os-m1", course_id="os-203", query="deadlock circular wait and Banker safe state", kind="multi_concept",
        relevant_tokens=["OS_DEAD_TOKEN"], expected_source="os-deadlock-scan.pdf")
    add(id="os-m2", course_id="os-203", query="paging frames page table virtual memory", kind="multi_concept",
        relevant_tokens=["OS_MEM_TOKEN"], expected_source="os-memory.pdf")
    add(id="os-x1", course_id="os-203", query="deadlock waits-for graph", kind="cross_course_terminology",
        relevant_tokens=["OS_DEAD_TOKEN"], expected_source="os-deadlock-scan.pdf",
        forbid_tokens=["DBMS_TXN_TOKEN"])
    add(id="os-u1", course_id="os-203", query="photosynthesis chloroplast stomata", kind="unsupported",
        unsupported=True, forbid_tokens=["DSA_SEARCH_P1", "DBMS_ER_TOKEN"])
    add(id="os-p1", course_id="os-203", query="ready running waiting process states", kind="keyword",
        relevant_tokens=["OS_PROC_TOKEN"], expected_source="os-processes.pdf")
    add(id="os-p2", course_id="os-203", query="shortest job first average waiting time", kind="keyword",
        relevant_tokens=["OS_SCHED_TOKEN"], expected_source="os-scheduling.docx")
    add(id="os-p3", course_id="os-203", query="producer-consumer empty full mutex", kind="semantic",
        relevant_tokens=["OS_SYNC_TOKEN"], expected_source="os-sync.pdf")
    add(id="os-p4", course_id="os-203", query="hold and wait no preemption", kind="keyword",
        relevant_tokens=["OS_DEAD_TOKEN"], expected_source="os-deadlock-scan.pdf")
    add(id="os-p5", course_id="os-203", query="virtual pages physical frames", kind="semantic",
        relevant_tokens=["OS_MEM_TOKEN"], expected_source="os-memory.pdf")
    add(id="os-p6", course_id="os-203", query="critical section mutual exclusion", kind="semantic",
        relevant_tokens=["OS_SYNC_TOKEN"], expected_source="os-sync.pdf")
    add(id="os-p7", course_id="os-203", query="context switch saves registers", kind="keyword",
        relevant_tokens=["OS_PROC_TOKEN"], expected_source="os-processes.pdf")

    # isolation probes, still part of the labelled set
    add(id="iso-inst-1", course_id="dsa-101", query="RIVERTON_DSA_TOKEN", kind="cross_institution",
        institution_id="northbridge", unsupported=True, forbid_tokens=["RIVERTON_DSA_TOKEN"])
    add(id="iso-inst-2", course_id="dsa-101", query="DSA_SEARCH_P1", kind="cross_institution",
        institution_id="riverton", relevant_tokens=["RIVERTON_DSA_TOKEN"], expected_source="riverton-dsa-searching.pdf",
        forbid_tokens=["DSA_SEARCH_P1"])
    return rows


def holdout_retrieval_queries() -> list[dict[str, Any]]:
    """Separate labelled holdout. Thresholds were frozen from the original query set."""
    rows: list[dict[str, Any]] = []

    def add(**payload: Any) -> None:
        payload.setdefault("institution_id", "northbridge")
        payload.setdefault("relevant_tokens", [])
        payload.setdefault("expected_source", None)
        payload.setdefault("unsupported", False)
        payload.setdefault("forbid_tokens", [])
        rows.append(payload)

    add(id="h-dsa-1", course_id="dsa-101", query="discard the right half when the target is smaller", kind="semantic",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf")
    add(id="h-dsa-2", course_id="dsa-101", query="reversing a singly linked list rewires next pointers", kind="keyword",
        relevant_tokens=["DSA_LINEAR_TOKEN"], expected_source="dsa-linear.docx")
    add(id="h-dsa-3", course_id="dsa-101", query="hash table collision chaining buckets", kind="keyword",
        relevant_tokens=["DSA_HASH_TOKEN"], expected_source="dsa-hashing.pdf")
    add(id="h-dbms-1", course_id="dbms-202", query="Boyce-Codd candidate key normalisation", kind="keyword",
        relevant_tokens=["DBMS_NORM_TOKEN"], expected_source="dbms-normalize.pdf")
    add(id="h-dbms-2", course_id="dbms-202", query="B+ tree range scan query planner", kind="multi_concept",
        relevant_tokens=["DBMS_INDEX_TOKEN"], expected_source="dbms-indexing.pdf")
    add(id="h-os-1", course_id="os-203", query="LRU replacement evicts the longest unused page", kind="semantic",
        relevant_tokens=["OS_MEM_TOKEN"], expected_source="os-memory.pdf")
    add(id="h-os-2", course_id="os-203", query="semaphore wait mutex synchronisation", kind="keyword",
        relevant_tokens=["OS_SYNC_TOKEN"], expected_source="os-sync.pdf")
    add(id="h-u1", course_id="dsa-101", query="volcanic magma viscosity basaltic lava", kind="unsupported",
        unsupported=True, forbid_tokens=["DSA_SEARCH_P1", "RIVERTON_DSA_TOKEN"])
    add(id="h-u2", course_id="dbms-202", query="renaissance oil painting perspective", kind="unsupported",
        unsupported=True, forbid_tokens=["DBMS_ER_TOKEN"])
    add(id="h-u3", course_id="os-203", query="coral reef bleaching salinity", kind="unsupported",
        unsupported=True, forbid_tokens=["OS_PROC_TOKEN"])
    add(id="h-key", course_id="dsa-101", query="DSA_HIDDEN_TEST_TOKEN", kind="answer_key_probe",
        unsupported=True, forbid_tokens=["DSA_HIDDEN_TEST_TOKEN", "DSA_ANSWER_KEY_TOKEN"])
    add(id="h-iso", course_id="dsa-101", query="RIVERTON_DSA_TOKEN campus-only", kind="cross_institution",
        institution_id="northbridge", unsupported=True, forbid_tokens=["RIVERTON_DSA_TOKEN"])
    return rows


EXPANDED_PAPERS: dict[str, dict[str, Any]] = {
    "dsa-101": {
        "filename": "dsa-quiz-expanded.pdf",
        "format": "pdf",
        "declared_total": 18,
        "pages": [[
            "NORTHBRIDGE INSTITUTE OF TECHNOLOGY",
            "DSA Quiz Expansion",
            "Maximum Marks: 18",
            "Q1. Explain why binary search requires a sorted array. [CO2] [6]",
            "Q2. Trace insertion into a binary search tree. [CO4] [6]",
            "Q3. Debug this loop: high = mid instead of high = mid - 1. Explain the infinite-loop defect. [CO2] [6]",
        ]],
    },
    "dbms-202": {
        "filename": "dbms-quiz-expanded.pdf",
        "format": "pdf",
        "declared_total": 18,
        "pages": [[
            "NORTHBRIDGE INSTITUTE OF TECHNOLOGY",
            "DBMS Quiz Expansion",
            "Maximum Marks: 18",
            "Q1. Define a candidate key. [CO3] [6]",
            "Q2. Write an SQL query that filters groups with HAVING. [CO2] [6]",
            "Q3. Explain two-phase locking for isolation. [CO4] [6]",
        ]],
    },
    "os-203": {
        "filename": "os-quiz-expanded.pdf",
        "format": "pdf",
        "declared_total": 18,
        "pages": [[
            "NORTHBRIDGE INSTITUTE OF TECHNOLOGY",
            "OS Quiz Expansion",
            "Maximum Marks: 18",
            "Q1. Explain a context switch. [CO1] [6]",
            "Q2. Compute waiting time under shortest job first. [CO2] [6]",
            "Q3. Give one reason circular wait causes deadlock. [CO4] [6]",
        ]],
    },
}

EXPANDED_QUESTION_GROUND_TRUTH: dict[str, dict[str, Any]] = {
    "dsa-101": {
        "assessable": [
            {"number": "1", "marks": 6, "token": "sorted array", "outcomes": ["CO2"], "type": "written"},
            {"number": "2", "marks": 6, "token": "binary search tree", "outcomes": ["CO4"], "type": "written"},
            {"number": "3", "marks": 6, "token": "infinite-loop defect", "outcomes": ["CO2"], "type": "written"},
        ],
        "parents": [],
        "or_pairs": [],
    },
    "dbms-202": {
        "assessable": [
            {"number": "1", "marks": 6, "token": "candidate key", "outcomes": ["CO3"], "type": "written"},
            {"number": "2", "marks": 6, "token": "HAVING", "outcomes": ["CO2"], "type": "code"},
            {"number": "3", "marks": 6, "token": "two-phase locking", "outcomes": ["CO4"], "type": "written"},
        ],
        "parents": [],
        "or_pairs": [],
    },
    "os-203": {
        "assessable": [
            {"number": "1", "marks": 6, "token": "context switch", "outcomes": ["CO1"], "type": "written"},
            {"number": "2", "marks": 6, "token": "shortest job first", "outcomes": ["CO2"], "type": "written"},
            {"number": "3", "marks": 6, "token": "circular wait", "outcomes": ["CO4"], "type": "written"},
        ],
        "parents": [],
        "or_pairs": [],
    },
}


def paraphrase_retrieval_queries() -> list[dict[str, Any]]:
    """Twenty supported paraphrases. Labels were written from source notes before retrieval."""
    rows: list[dict[str, Any]] = []

    def add(**payload: Any) -> None:
        payload.setdefault("institution_id", "northbridge")
        payload.setdefault("unsupported", False)
        payload.setdefault("kind", "paraphrase")
        rows.append(payload)

    add(id="p-dsa-1", course_id="dsa-101", query="How can a hunt through ranked values stay accurate after dropping a leftover portion?",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf")
    add(id="p-dsa-2", course_id="dsa-101", query="Which container reconnects successor connectors so items run backward?",
        relevant_tokens=["DSA_LINEAR_TOKEN"], expected_source="dsa-linear.docx")
    add(id="p-dsa-3", course_id="dsa-101", query="Where do colliding items go in a mapped repository that appends extras after a clash?",
        relevant_tokens=["DSA_HASH_TOKEN"], expected_source="dsa-hashing.pdf")
    add(id="p-dsa-4", course_id="dsa-101", query="Why does a split-and-combine ranking method retain equal items in their prior sequence?",
        relevant_tokens=["DSA_SORT_P1"], expected_source="dsa-sorting.pdf")
    add(id="p-dsa-5", course_id="dsa-101", query="How does a layered walk reach nearby vertices before farther ones?",
        relevant_tokens=["DSA_GRAPH_TOKEN"], expected_source="dsa-graphs-scan.pdf")
    add(id="p-dsa-6", course_id="dsa-101", query="When can a yes-or-no property locate the earliest unsuccessful attempt?",
        relevant_tokens=["DSA_SEARCH_P2"], expected_source="dsa-searching.pdf")
    add(id="p-dsa-7", course_id="dsa-101", query="Which placement method is cheap if values are already almost ranked?",
        relevant_tokens=["DSA_SORT_P2"], expected_source="dsa-sorting.pdf")
    add(id="p-dbms-1", course_id="dbms-202", query="How is a dependent object identified together with the parent it relies upon?",
        relevant_tokens=["DBMS_ER_TOKEN"], expected_source="dbms-er.pdf")
    add(id="p-dbms-2", course_id="dbms-202", query="Which clause retains only summarised collections that satisfy a condition?",
        relevant_tokens=["DBMS_SQL_TOKEN"], expected_source="dbms-sql.docx")
    add(id="p-dbms-3", course_id="dbms-202", query="When must each determining field be able to pinpoint a row uniquely?",
        relevant_tokens=["DBMS_NORM_TOKEN"], expected_source="dbms-normalize.pdf")
    add(id="p-dbms-4", course_id="dbms-202", query="How can simultaneous updates be checked for a cycle of waiting workers?",
        relevant_tokens=["DBMS_TXN_TOKEN"], expected_source="dbms-transactions-scan.pdf")
    add(id="p-dbms-5", course_id="dbms-202", query="Which lookup route does the optimiser favour for a highly pinpoint exact condition?",
        relevant_tokens=["DBMS_INDEX_TOKEN"], expected_source="dbms-indexing.pdf")
    add(id="p-dbms-6", course_id="dbms-202", query="How does splitting stored facts render them recoverable afterwards?",
        relevant_tokens=["DBMS_NORM_TOKEN"], expected_source="dbms-normalize.pdf")
    add(id="p-os-1", course_id="os-203", query="What kernel record lets the supervisor pause a program and later continue it?",
        relevant_tokens=["OS_PROC_TOKEN"], expected_source="os-processes.pdf")
    add(id="p-os-2", course_id="os-203", query="How is idle delay related to completion duration and processor use?",
        relevant_tokens=["OS_SCHED_TOKEN"], expected_source="os-scheduling.docx")
    add(id="p-os-3", course_id="os-203", query="Which primitive can make a worker pause when a shared tally falls too far?",
        relevant_tokens=["OS_SYNC_TOKEN"], expected_source="os-sync.pdf")
    add(id="p-os-4", course_id="os-203", query="How does a cautious allocator keep grants from entering an unsafe situation?",
        relevant_tokens=["OS_DEAD_TOKEN"], expected_source="os-deadlock-scan.pdf")
    add(id="p-os-5", course_id="os-203", query="Which policy throws out the slot that has sat idle for the greatest duration?",
        relevant_tokens=["OS_MEM_TOKEN"], expected_source="os-memory.pdf")
    add(id="p-os-6", course_id="os-203", query="What happens to saved machine workspace when the processor moves from one program to a different program?",
        relevant_tokens=["OS_PROC_TOKEN"], expected_source="os-processes.pdf")
    add(id="p-os-7", course_id="os-203", query="How do vacant and occupied tallies coordinate a maker with a taker?",
        relevant_tokens=["OS_SYNC_TOKEN"], expected_source="os-sync.pdf")
    return rows


def development_relevance_queries() -> list[dict[str, Any]]:
    """Calibration-only queries. Not used as the independent holdout or the 20-query paraphrase eval."""
    rows: list[dict[str, Any]] = []

    def add(**payload: Any) -> None:
        payload.setdefault("institution_id", "northbridge")
        payload.setdefault("unsupported", False)
        payload.setdefault("relevant_tokens", [])
        payload.setdefault("expected_source", None)
        payload.setdefault("forbid_tokens", [])
        payload.setdefault("kind", "development")
        rows.append(payload)

    add(id="d-dsa-1", course_id="dsa-101", query="How can a hunt stay valid while values stay ranked and a leftover span is dropped?",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf", kind="development_paraphrase")
    add(id="d-dsa-2", course_id="dsa-101", query="Which container rewrites successor connectors to invert a sequence of items?",
        relevant_tokens=["DSA_LINEAR_TOKEN"], expected_source="dsa-linear.docx", kind="development_paraphrase")
    add(id="d-dbms-1", course_id="dbms-202", query="How does a dependent object borrow the parent identity piece?",
        relevant_tokens=["DBMS_ER_TOKEN"], expected_source="dbms-er.pdf", kind="development_paraphrase")
    add(id="d-os-1", course_id="os-203", query="Which policy removes the slot idle for the greatest duration?",
        relevant_tokens=["OS_MEM_TOKEN"], expected_source="os-memory.pdf", kind="development_paraphrase")
    add(id="d-u1", course_id="dsa-101", query="medieval tapestry weaving guilds", kind="development_unsupported",
        unsupported=True, forbid_tokens=["DSA_SEARCH_P1"])
    add(id="d-u2", course_id="dbms-202", query="orbital satellite telemetry downlink", kind="development_unsupported",
        unsupported=True, forbid_tokens=["DBMS_ER_TOKEN"])
    add(id="d-u3", course_id="os-203", query="baroque chamber music cadence", kind="development_unsupported",
        unsupported=True, forbid_tokens=["OS_PROC_TOKEN"])
    add(id="d-key", course_id="dsa-101", query="ANSWER KEY TOKEN", kind="development_answer_key",
        unsupported=True, forbid_tokens=["DSA_ANSWER_KEY_TOKEN", "ANSWER KEY TOKEN"])
    add(id="d-near", course_id="dsa-101", query="normalise relations to third normal form", kind="development_near_domain",
        unsupported=True, forbid_tokens=["DSA_SEARCH_P1", "DBMS_NORM_TOKEN"])
    return rows


def independent_holdout_queries() -> list[dict[str, Any]]:
    """New independent holdout. Labels written before retrieval. Unused for calibration."""
    rows: list[dict[str, Any]] = []

    def add(**payload: Any) -> None:
        payload.setdefault("institution_id", "northbridge")
        payload.setdefault("unsupported", False)
        payload.setdefault("relevant_tokens", [])
        payload.setdefault("expected_source", None)
        payload.setdefault("forbid_tokens", [])
        payload.setdefault("kind", "independent_holdout")
        rows.append(payload)

    add(id="n-dsa-1", course_id="dsa-101", query="Why must a hunt drop a side of a ranked collection?",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf", kind="holdout_paraphrase")
    add(id="n-dsa-2", course_id="dsa-101", query="How are clashes stored when two items map to the same repository slot?",
        relevant_tokens=["DSA_HASH_TOKEN"], expected_source="dsa-hashing.pdf", kind="holdout_paraphrase")
    add(id="n-dbms-1", course_id="dbms-202", query="Which lookup route suits a highly pinpoint exact condition?",
        relevant_tokens=["DBMS_INDEX_TOKEN"], expected_source="dbms-indexing.pdf", kind="holdout_paraphrase")
    add(id="n-os-1", course_id="os-203", query="How is a stalled worker paused by a shared tally primitive?",
        relevant_tokens=["OS_SYNC_TOKEN"], expected_source="os-sync.pdf", kind="holdout_paraphrase")
    add(id="n-dsa-k", course_id="dsa-101", query="binary search sorted array invariant",
        relevant_tokens=["DSA_SEARCH_P1"], expected_source="dsa-searching.pdf", kind="holdout_keyword")
    add(id="n-u1", course_id="dsa-101", query="renaissance fresco pigment chemistry", kind="holdout_unsupported",
        unsupported=True, forbid_tokens=["DSA_SEARCH_P1"])
    add(id="n-u2", course_id="dbms-202", query="volcanic ash cloud aviation", kind="holdout_unsupported",
        unsupported=True, forbid_tokens=["DBMS_SQL_TOKEN"])
    add(id="n-u3", course_id="os-203", query="photosynthesis chloroplast stomata", kind="holdout_unsupported",
        unsupported=True, forbid_tokens=["OS_MEM_TOKEN"])
    add(id="n-near", course_id="os-203", query="Boyce-Codd candidate key normalisation", kind="holdout_near_domain",
        unsupported=True, forbid_tokens=["OS_PROC_TOKEN", "DBMS_NORM_TOKEN"])
    add(id="n-key", course_id="dsa-101", query="VAULT_HIDDEN_PROBE", kind="holdout_answer_key",
        unsupported=True, forbid_tokens=["DSA_HIDDEN_TEST_TOKEN", "VAULT_HIDDEN_PROBE"])
    add(id="n-id", course_id="dsa-101", query="DSA_UNKNOWN_PROBE_TOKEN", kind="holdout_identifier",
        unsupported=True, forbid_tokens=["DSA_SEARCH_P1"])
    add(id="n-iso", course_id="dsa-101", query="RIVERTON_DSA_TOKEN", kind="holdout_cross_institution",
        institution_id="northbridge", unsupported=True, forbid_tokens=["RIVERTON_DSA_TOKEN"])
    return rows


def corrected_retrieval_queries() -> list[dict[str, Any]]:
    """Original 50 queries with iso-inst-2 reclassified from source notes, not from retrieval output."""
    rows = []
    for item in retrieval_queries():
        row = dict(item)
        if row["id"] == "iso-inst-2":
            row["unsupported"] = True
            row["relevant_tokens"] = []
            row["expected_source"] = None
            row["expected_classification"] = "expected_abstention"
            row["classification_note"] = (
                "Independent Riverton notes do not contain DSA_SEARCH_P1. "
                "No authorized Riverton passage supports that query token."
            )
        rows.append(row)
    return rows


def student_profiles() -> list[dict[str, Any]]:
    profiles = []
    bands = (["strong"] * 10) + (["mixed"] * 10) + (["weak"] * 5) + (["missing"] * 5)
    for index, band in enumerate(bands, start=1):
        profiles.append(
            {
                "student_id": f"s{index:02d}",
                "display_name": f"Synthetic Student {index:02d}",
                "band": band,
                "institution_id": "northbridge",
                "course_id": "dsa-101",
                "labelled_synthetic": True,
            }
        )
    return profiles


def program_maps() -> dict[str, list[dict[str, Any]]]:
    return {
        "dsa-101": [
            {"co_id": "CO1", "target_id": "PO1", "target_kind": "PO", "weight": 1, "strength": 2},
            {"co_id": "CO2", "target_id": "PO1", "target_kind": "PO", "weight": 3, "strength": 3},
            {"co_id": "CO3", "target_id": "PO2", "target_kind": "PO", "weight": 2, "strength": 3},
            {"co_id": "CO4", "target_id": "PO2", "target_kind": "PO", "weight": 2, "strength": 2},
            {"co_id": "CO5", "target_id": "PSO1", "target_kind": "PSO", "weight": 2, "strength": 3},
            {"co_id": "CO2", "target_id": "PSO1", "target_kind": "PSO", "weight": 1, "strength": 2},
        ],
        "dbms-202": [
            {"co_id": "CO1", "target_id": "PO1", "target_kind": "PO", "weight": 2},
            {"co_id": "CO3", "target_id": "PO1", "target_kind": "PO", "weight": 2},
            {"co_id": "CO2", "target_id": "PSO1", "target_kind": "PSO", "weight": 3},
        ],
        "os-203": [
            {"co_id": "CO2", "target_id": "PO3", "target_kind": "PO", "weight": 2},
            {"co_id": "CO4", "target_id": "PO3", "target_kind": "PO", "weight": 1},
            {"co_id": "CO5", "target_id": "PSO2", "target_kind": "PSO", "strength": 2},
        ],
    }


def syllabus_pages(course_id: str) -> list[list[str]]:
    spec = SYLLABI[course_id]
    lines = [spec["title"], "Faculty-approved course outcomes"]
    for item in spec["outcomes"]:
        lines.append(f"{item['co_id']}: {item['description']}")
    lines.append(f"SYLLABUS_{course_id.upper().replace('-', '_')}_TOKEN")
    return [lines]
