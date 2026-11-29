"""M0 comparison exports preserve candidate roles without inventing raw offsets."""

from scripts.nlp.export_w9_reference import reference


def test_reference_exports_category_and_negative_brand_candidates() -> None:
    result = reference("Sony değil JBL bluetooth kulaklık")
    assert result["category"] == "bluetooth_kulaklik"
    assert ["brand", "sony"] in result["candidate_keys"]
    assert ["brand", "jbl"] in result["candidate_keys"]
    assert result["spans"] == []
    assert result["ood"] == "in_domain"


def test_reference_exports_ood_and_material_role() -> None:
    assert reference("yarın hava nasıl")["ood"] == "ood"
    result = reference("deri siyah erkek mont")
    assert ["material", "deri"] in result["candidate_keys"]
