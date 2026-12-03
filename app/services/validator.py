from rdflib import Graph


class OntologyValidationError(ValueError):
    pass


def validate_ontology_syntax(content: str, ontology_format: str) -> int:
    """Validates RDF/OWL syntax and returns the triple count."""
    graph = Graph()
    try:
        graph.parse(data=content, format=ontology_format)
    except Exception as exc:
        raise OntologyValidationError(f"Invalid {ontology_format} syntax: {exc}") from exc
    return len(graph)
