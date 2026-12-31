"""Regression checks for the public paper references."""

import pytest

from scripts import check_release

PAPER_ID = b"2612.46857"


def scan(text):
    errors = []
    check_release.scan("example", text, [], errors)
    return errors


@pytest.mark.parametrize("reference", [
    b"https://arxiv.org/abs/2612.46857",
    b"https://arxiv.org/pdf/2612.46857.pdf",
    b"https://arxiv.org/html/2612.46857",
    b"https://huggingface.co/papers/2612.46857",
    b"https://img.shields.io/badge/arXiv-2612.46857-b31b1b.svg",
    b"arXiv:2612.46857",
    b"eprint = {2612.46857}",
    PAPER_ID,
])
def test_only_the_assigned_paper_id_is_accepted(reference):
    assert not scan(reference)
    for wrong in (PAPER_ID[:-1], PAPER_ID + b"0", PAPER_ID[:-1] + b"8"):
        assert scan(reference + b" " + reference.replace(PAPER_ID, wrong))


def test_rejects_empty_links_and_placeholders():
    assert scan(b"https://arxiv.org/abs/2612.46857".removesuffix(PAPER_ID))
    pending = b" ".join([b"ID", b"pending"])
    assert scan(b"arXiv preprint (" + pending + b")")
    assert scan(b"arXiv " + pending.upper())
