from tree_sitter import Parser, Language
import tree_sitter_python
import tree_sitter_javascript
import tree_sitter_typescript
import tree_sitter_java
from pathlib import PurePosixPath
import os

GRAMMARS = {
    ".py": tree_sitter_python.language,
    ".js": tree_sitter_javascript.language,
    ".jsx": tree_sitter_javascript.language,
    ".ts": tree_sitter_typescript.language_typescript,
    ".tsx": tree_sitter_typescript.language_tsx,
    ".java": tree_sitter_java.language,
}


def supported(path):
    return PurePosixPath(path).suffix in GRAMMARS


def complexity(code, file):
    suffix = PurePosixPath(file).suffix
    root = Parser(Language(GRAMMARS[suffix]())).parse(code.encode()).root_node
    if suffix != ".py" and root.has_error:
        todo = [root]
        while todo:
            part = todo.pop()
            if part.is_error or part.is_missing:
                yield dict(
                    file=file,
                    line=part.start_point.row + 1,
                    category="Bug",
                    severity="High",
                    title="Possible syntax error",
                    rule="syntax",
                    suggestion="Check the syntax near this line using the language compiler.",
                    source="Tree-sitter",
                )
                break
            todo.extend(reversed([child for child in part.children if child.has_error]))
    functions = {
        "function_definition",
        "function_declaration",
        "function_expression",
        "arrow_function",
        "method_definition",
        "method_declaration",
        "constructor_declaration",
    }
    limit = os.getenv("MAX_BRANCHES", "10")
    threshold = (
        int(limit)
        if limit.isascii() and limit.isdecimal() and 0 < len(limit) < 4
        else 10
    )
    stack = [root]
    while stack:
        node = stack.pop()
        stack.extend(node.named_children)
        if node.type not in functions:
            continue
        nodes = [node.child_by_field_name("body")]
        score = 1
        while nodes:
            child = nodes.pop()
            if (
                not child
                or child.type in functions
                or child.type in {"class_definition", "class_declaration"}
            ):
                continue
            score += child.type in {
                "if_statement",
                "elif_clause",
                "for_statement",
                "while_statement",
                "except_clause",
                "boolean_operator",
                "conditional_expression",
                "ternary_expression",
                "catch_clause",
                "switch_case",
                "enhanced_for_statement",
                "switch_label",
                "for_in_statement",
            }
            nodes.extend(child.named_children)
        if score > threshold:
            yield dict(
                file=file,
                line=node.start_point.row + 1,
                category="Quality",
                severity="Medium",
                title=f"High branch complexity ({score})",
                suggestion="Extract independent branches into named helper functions.",
                rule="branches",
                source="Tree-sitter",
            )


def quality_review(code, file):
    """Static benchmark uses exactly the same checks as live reviews."""
    from .engine import static_file

    return static_file(code, file)[0]
