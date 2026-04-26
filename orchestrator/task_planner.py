import json
from pathlib import Path
from collections import defaultdict, deque
from typing import Dict, List, Optional, Set, Tuple
from itertools import chain

import spacy
from nltk.corpus import wordnet

from .models import TaskElaborationResult, TaskNode, TaskGraph


BASE_DIR = Path(__file__).resolve().parent.parent
REGISTRY_DIR = BASE_DIR / "registry"
ATDP_DIR = REGISTRY_DIR / "atdp"
CAPABILITIES_DIR = REGISTRY_DIR / "capabilities"
AGENTS_DIR = REGISTRY_DIR / "agents"

try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    raise OSError(
        "SpaCy model 'en_core_web_sm' is not installed.\n"
        "Run:\n\n    python -m spacy download en_core_web_sm"
    )


def load_json_file(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_all_atdp_tasks() -> List[dict]:
    tasks: List[dict] = []

    for file_path in ATDP_DIR.glob("*.json"):
        data = load_json_file(file_path)
        tasks.extend(data.get("tasks", []))

    return tasks


def load_all_capabilities() -> Dict[str, dict]:
    capabilities: Dict[str, dict] = {}

    for file_path in CAPABILITIES_DIR.glob("*.json"):
        data = load_json_file(file_path)

        for server in data.get("servers", []):
            for capability in server.get("capabilities", []):
                capabilities[capability["capability_id"]] = capability

    return capabilities


def load_agent_directory() -> List[dict]:
    path = AGENTS_DIR / "agents" / "agent_directory.json"
    if not path.exists():
        path = AGENTS_DIR / "agent_directory.json"

    data = load_json_file(path)
    return data.get("agents", [])


def normalize_text(value: str) -> str:
    return value.strip().lower() if value else ""


def normalize_compact(value: str) -> str:
    """
    Lowercase + remove spaces, underscores and hyphens.
    Useful for comparing reserve_table vs reserve table vs reserve-table.
    """
    if not value:
        return ""
    return (
        value.strip()
        .lower()
        .replace("_", "")
        .replace("-", "")
        .replace(" ", "")
    )


def get_synonyms(word: str) -> List[str]:
    return list(set(
        lemma.name().lower().replace("_", " ")
        for syn in wordnet.synsets(word)
        for lemma in syn.lemmas()
    ))


def extract_semantic_terms(text: str) -> Set[str]:
    """
    Similar spirit to your Spec2Chat tag extraction:
    - tokenize with spaCy
    - keep NOUN/VERB/ADJ
    - expand with WordNet synonyms
    """
    if not text:
        return set()

    doc = nlp(text.lower())
    raw_terms = [
        token.lemma_.lower()
        for token in doc
        if token.pos_ in ("NOUN", "VERB", "ADJ") and not token.is_stop
    ]

    synonyms = list(set(chain.from_iterable(get_synonyms(term) for term in raw_terms)))
    all_terms = set(raw_terms + synonyms)

    compact_terms = {
        normalize_compact(term)
        for term in all_terms
        if term and normalize_compact(term)
    }

    return compact_terms


def semantic_similarity_score(intent_text: str, task_text: str, task_id_text: str = "") -> float:
    """
    Lightweight semantic score based on overlap of semantic terms.
    """
    source_terms = extract_semantic_terms(intent_text)
    target_terms = extract_semantic_terms(task_text + " " + task_id_text)

    if not source_terms or not target_terms:
        return 0.0

    intersection = source_terms & target_terms
    union = source_terms | target_terms

    return len(intersection) / len(union) if union else 0.0


def find_task_by_intent(tasks: List[dict], domain: str, intent: str) -> Optional[dict]:
    """
    Matching strategy:
    1. exact match on task.intent
    2. normalized compact match
    3. semantic fallback using spaCy + WordNet
    """
    normalized_intent = normalize_text(intent)
    compact_intent = normalize_compact(intent)

    domain_tasks = [
        task for task in tasks
        if normalize_text(task.get("domain", "")) == normalize_text(domain)
    ]

    # 1. Exact match
    for task in domain_tasks:
        if normalize_text(task.get("intent", "")) == normalized_intent:
            return task

    # 2. Normalized compact match
    for task in domain_tasks:
        task_intent = task.get("intent", "")
        task_id = task.get("task_id", "")

        if (
            normalize_compact(task_intent) == compact_intent
            or normalize_compact(task_id) == compact_intent
        ):
            return task

    # 3. Semantic fallback
    best_task = None
    best_score = 0.0

    for task in domain_tasks:
        score = semantic_similarity_score(
            intent_text=intent,
            task_text=task.get("intent", ""),
            task_id_text=task.get("task_id", "")
        )

        if score > best_score:
            best_score = score
            best_task = task

    # threshold conservador para no emparejar cualquier cosa
    if best_task and best_score >= 0.20:
        print(
            f"[DEBUG] Semantic task match for domain='{domain}', intent='{intent}' "
            f"-> task='{best_task.get('task_id')}' (score={best_score:.3f})"
        )
        return best_task

    return None


def find_candidate_agents_for_capabilities(
    capability_ids: List[str], agents: List[dict]
) -> List[str]:
    capability_set = set(capability_ids)
    candidates: Set[str] = set()

    for agent in agents:
        executable = set(agent.get("executable_capabilities", []))
        if capability_set & executable:
            candidates.add(agent["agent_id"])

    return sorted(candidates)


def merge_task_inputs(task_decl: dict, capabilities: Dict[str, dict]) -> List[str]:
    merged: Set[str] = set(task_decl.get("inputs", []))

    for capability_id in task_decl.get("capabilities", []):
        capability = capabilities.get(capability_id)
        if capability:
            merged.update(capability.get("inputs", []))

    return sorted(merged)


def merge_task_outputs(task_decl: dict, capabilities: Dict[str, dict]) -> List[str]:
    merged: Set[str] = set(task_decl.get("outputs", []))

    for capability_id in task_decl.get("capabilities", []):
        capability = capabilities.get(capability_id)
        if capability:
            merged.update(capability.get("outputs", []))

    return sorted(merged)


def merge_task_preconditions(task_decl: dict, capabilities: Dict[str, dict]) -> List[str]:
    merged: Set[str] = set(task_decl.get("preconditions", []))

    for capability_id in task_decl.get("capabilities", []):
        capability = capabilities.get(capability_id)
        if capability:
            merged.update(capability.get("preconditions", []))

    return sorted(merged)


def merge_task_postconditions(task_decl: dict, capabilities: Dict[str, dict]) -> List[str]:
    merged: Set[str] = set(task_decl.get("postconditions", []))

    for capability_id in task_decl.get("capabilities", []):
        capability = capabilities.get(capability_id)
        if capability:
            merged.update(capability.get("postconditions", []))

    return sorted(merged)


def build_task_nodes(
    elaboration: TaskElaborationResult,
    atdp_tasks: List[dict],
    capabilities: Dict[str, dict],
    agents: List[dict]
) -> List[TaskNode]:
    nodes: List[TaskNode] = []
    seen_task_ids: Set[str] = set()

    for domain, intents in elaboration.tasks.items():
        for intent in intents:
            task_decl = find_task_by_intent(atdp_tasks, domain, intent)

            if not task_decl:
                print(f"[WARN] No ATDP task found for domain='{domain}', intent='{intent}'")
                continue

            if task_decl["task_id"] in seen_task_ids:
                continue

            candidate_capabilities = task_decl.get("capabilities", [])
            candidate_agents = find_candidate_agents_for_capabilities(
                candidate_capabilities, agents
            )

            node = TaskNode(
                id=task_decl["task_id"],
                task_id=task_decl["task_id"],
                domain=task_decl["domain"],
                intent=intent,
                inputs=merge_task_inputs(task_decl, capabilities),
                outputs=merge_task_outputs(task_decl, capabilities),
                preconditions=merge_task_preconditions(task_decl, capabilities),
                postconditions=merge_task_postconditions(task_decl, capabilities),
                candidate_capabilities=candidate_capabilities,
                candidate_agents=candidate_agents
            )

            nodes.append(node)
            seen_task_ids.add(task_decl["task_id"])

    return nodes


def infer_edges(nodes: List[TaskNode], atdp_tasks: List[dict]) -> List[Tuple[str, str]]:
    """
    Priority:
    1. explicit depends_on in ATDP
    2. postconditions(source) -> preconditions(target)
    3. outputs(source) -> inputs(target)
    """
    edges: Set[Tuple[str, str]] = set()
    task_index = {task["task_id"]: task for task in atdp_tasks}

    for source in nodes:
        for target in nodes:
            if source.id == target.id:
                continue

            target_decl = task_index.get(target.task_id, {})

            # 1. Explicit dependency
            explicit_dependencies = set(target_decl.get("depends_on", []))
            if source.task_id in explicit_dependencies:
                edges.add((source.id, target.id))
                continue

            # 2. Semantic dependency
            shared_semantics = set(source.postconditions) & set(target.preconditions)
            if shared_semantics:
                edges.add((source.id, target.id))
                continue

            # 3. Data dependency
            shared_data = set(source.outputs) & set(target.inputs)
            if shared_data:
                edges.add((source.id, target.id))

    return sorted(edges)


def topological_sort(nodes: List[TaskNode], edges: List[Tuple[str, str]]) -> List[str]:
    graph = defaultdict(list)
    indegree = {node.id: 0 for node in nodes}

    for src, dst in edges:
        graph[src].append(dst)
        indegree[dst] += 1

    queue = deque(sorted([node_id for node_id, degree in indegree.items() if degree == 0]))
    ordered: List[str] = []

    while queue:
        current = queue.popleft()
        ordered.append(current)

        for neighbor in sorted(graph[current]):
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                queue.append(neighbor)

    if len(ordered) < len(nodes):
        remaining = [node.id for node in nodes if node.id not in ordered]
        ordered.extend(sorted(remaining))

    return ordered


def build_task_graph(elaboration: TaskElaborationResult) -> TaskGraph:
    atdp_tasks = load_all_atdp_tasks()
    capabilities = load_all_capabilities()
    agents = load_agent_directory()

    nodes = build_task_nodes(elaboration, atdp_tasks, capabilities, agents)
    edges = infer_edges(nodes, atdp_tasks)
    execution_order = topological_sort(nodes, edges)

    return TaskGraph(
        nodes=nodes,
        edges=edges,
        execution_order=execution_order
    )