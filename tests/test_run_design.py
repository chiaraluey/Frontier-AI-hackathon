from run_design import extract_html


def test_extract_html_discards_think_blocks():
    internal = "<!doctype html><html><body>internal draft</body></html>"
    answer = "<!doctype html><html><body>final answer</body></html>"
    assert extract_html(f"<think>{internal}</think>{answer}") == answer
