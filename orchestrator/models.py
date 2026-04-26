from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass
class TaskElaborationResult:
    user_input: str
    detected_domains: List[str]
    main_domain: str
    tasks: Dict[str, List[str]]
    active_intent: str


@dataclass
class TaskNode:
    id: str
    task_id: str
    domain: str
    intent: str
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    preconditions: List[str] = field(default_factory=list)
    postconditions: List[str] = field(default_factory=list)
    candidate_capabilities: List[str] = field(default_factory=list)
    candidate_agents: List[str] = field(default_factory=list)


@dataclass
class TaskGraph:
    nodes: List[TaskNode]
    edges: List[Tuple[str, str]]
    execution_order: List[str]