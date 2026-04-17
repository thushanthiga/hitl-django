class BaseAgent:
    def __init__(self, agent_id, name, icon, description, color, system_prompt):
        self.id = agent_id
        self.name = name
        self.icon = icon
        self.description = description
        self.color = color
        self.system_prompt = system_prompt

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "icon": self.icon,
            "description": self.description,
            "color": self.color,
            "systemPrompt": self.system_prompt
        }
