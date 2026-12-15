from dataclasses import dataclass


@dataclass(frozen=True)
class FeatureFlags:
    rag: bool = True
    read_tools: bool = True
    write_tools: bool = True
    tool_list_documents: bool = True
    tool_search_documents_keyword: bool = True
    tool_get_document_pages: bool = True
    write_create_reminder: bool = True
    write_delete_reminder: bool = True
    write_undo: bool = True

    def tool_enabled(self, name: str) -> bool:
        mapping = {
            "list_documents": self.tool_list_documents,
            "search_documents_keyword": self.tool_search_documents_keyword,
            "get_document_pages": self.tool_get_document_pages,
            "create_reminder": self.write_create_reminder,
            "delete_reminder": self.write_delete_reminder,
            "undo_write_action": self.write_undo,
        }
        return mapping.get(name, True)
