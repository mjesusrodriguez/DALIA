from typing import List, Dict, Any


class BaseAgent(object):
    def __init__(self, agent_id: str, executable_capabilities: List[str]) -> None:
        self.agent_id = agent_id
        self.executable_capabilities = executable_capabilities

    def can_execute(self, capability_id: str) -> bool:
        return capability_id in self.executable_capabilities

    def execute(self, capability_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError("Subclasses must implement execute()")