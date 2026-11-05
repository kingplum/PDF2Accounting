from pdf2accounting.core.validator import validate_invoice

def test_missing_required_fields():
    result = validate_invoice({})
    assert not result["valid"]
    assert result["errors"]
