from uuid import UUID

from sqlalchemy.orm import Session

from app.models.legal_provision import DocumentProvision
from app.services.legal_structure.parser import ParsedLegalDocument


def _unique_provisions(provisions):
    """Keep the most complete extracted text for repeated legal identifiers.

    Consolidated PDFs can repeat provision-looking headings in tables of
    contents and amendment notes. The database stores one canonical row per
    provision number, so prefer the candidate with the most source text.
    """
    selected = {}
    for position, provision in enumerate(provisions):
        section = provision.section
        key = (section.provision_type, section.section_number)
        current = selected.get(key)
        if current is None:
            selected[key] = (position, provision)
            continue

        kept_position, kept = current
        current_score = (len(kept.original_text.strip()), not kept.section.is_omitted)
        new_score = (len(provision.original_text.strip()), not section.is_omitted)
        if new_score > current_score:
            selected[key] = (position, provision)
            retained = provision
        else:
            retained = kept
        warning = (
            f"Repeated {section.provision_type.lower()} number {section.section_number}; "
            "retained the candidate with the most extracted source text."
        )
        if warning not in retained.warnings:
            retained.warnings.append(warning)

    return [item[1] for item in sorted(selected.values(), key=lambda item: item[0])]


def _unique_schedules(schedules):
    selected = {}
    for position, schedule in enumerate(schedules):
        current = selected.get(schedule.provision_number)
        if current is None or len(schedule.original_text) > len(current[1].original_text):
            selected[schedule.provision_number] = (position, schedule)
    return [item[1] for item in sorted(selected.values(), key=lambda item: item[0])]


def persist_legal_provisions(
    db: Session,
    document_version_id: UUID,
    parsed: ParsedLegalDocument,
) -> int:
    """Replace the parsed provisions for one version in the caller's transaction."""
    chapter_by_section = {
        section.section_number: chapter.chapter_number
        for chapter in parsed.hierarchy.chapters
        for section in chapter.sections
    }

    db.query(DocumentProvision).filter(
        DocumentProvision.document_version_id == document_version_id
    ).delete(synchronize_session=False)

    provisions = _unique_provisions(parsed.provisions)
    schedules = _unique_schedules(parsed.schedules)
    rows = [
        DocumentProvision(
            document_version_id=document_version_id,
            parent_id=None,
            provision_type=provision.section.provision_type,
            provision_number=provision.section.section_number,
            chapter_number=chapter_by_section.get(
                provision.section.section_number
            ),
            title=provision.section.title,
            original_text=provision.original_text,
            structure=[node.model_dump(mode="json") for node in provision.structure],
            source_spans=[
                span.model_dump(mode="json")
                for span in provision.source_spans
            ],
            parser_warnings=provision.warnings,
            page_number=provision.section.page_number,
            block_order=provision.section.block_order,
            source_start_offset=provision.section.source_start_offset,
            sort_order=sort_order,
            is_omitted=provision.section.is_omitted,
        )
        for sort_order, provision in enumerate(provisions)
    ]

    rows.extend(
        DocumentProvision(
            document_version_id=document_version_id,
            parent_id=None,
            provision_type="SCHEDULE",
            provision_number=schedule.provision_number,
            title=schedule.title,
            original_text=schedule.original_text,
            structure=[node.model_dump(mode="json") for node in schedule.structure],
            source_spans=[span.model_dump(mode="json") for span in schedule.source_spans],
            parser_warnings=[],
            page_number=schedule.page_number,
            block_order=schedule.block_order,
            source_start_offset=0,
            sort_order=len(rows) + index,
            is_omitted=False,
        )
        for index, schedule in enumerate(schedules)
    )

    db.add_all(rows)
    db.flush()
    return len(rows)
