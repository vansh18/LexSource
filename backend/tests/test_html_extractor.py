from app.services.ingestion.html_extractor import (
    extract_html
)


def test_html_extraction(tmp_path):

    html_path = tmp_path / "sample.html"

    html_path.write_text(
        """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Information Technology Act</title>
        </head>
        <body>
            <nav>Website Navigation</nav>

            <main>
                <h1>Information Technology Act, 2000</h1>

                <h2 id="section-43">
                    Section 43
                </h2>

                <p>
                    Penalty and compensation for damage
                    to computer resources.
                </p>
            </main>

            <footer>Website Footer</footer>
        </body>
        </html>
        """,
        encoding="utf-8"
    )

    result = extract_html(html_path)

    assert result.source_format == "HTML"

    assert result.document_title == (
        "Information Technology Act"
    )

    assert "Section 43" in result.full_text

    assert "Website Navigation" not in result.full_text

    assert "Website Footer" not in result.full_text

    assert result.total_blocks >= 2

    assert any(
        block.element_id == "section-43"
        for block in result.pages[0].blocks
    )
