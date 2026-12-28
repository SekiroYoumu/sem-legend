"""Annotation geometry and exported pixels must be independent of screen zoom."""
import json
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image

from semlegend.core import Annotations, Settings, analyze, export_image, render
from semlegend.workspace import visible_tile


@pytest.fixture
def specimen(tmp_path):
    path = tmp_path / 'specimen.png'
    Image.new('L', (800, 480), 76).save(path)
    return analyze(path, use_ocr=False)


def test_move_to_extreme_edges_keeps_scale_and_outline(specimen, tmp_path):
    settings = Settings(outline=True, bar_nm=10000)
    default, original = render(specimen, settings, manual_scale=100)
    marks = Annotations(bar=(1, 0), caption='(b)', caption_pos=(1, 1))
    image, report = render(specimen, settings, manual_scale=100, marks=marks)
    assert report['bar_pixels'] == original['bar_pixels'] == 100
    bar = report['annotation_boxes']['bar']
    caption = report['annotation_boxes']['caption']
    assert bar[1] == 0 and bar[2] == image.width
    assert caption[2:] == image.size
    assert np.asarray(image.crop(original['annotation_boxes']['bar'])).max() == 76
    assert np.asarray(image.crop(caption)).max() == 255
    assert np.asarray(default.crop(caption)).max() == 76
    assert np.asarray(default.crop(original['annotation_boxes']['bar'])).max() == 255
    dest, _ = export_image(specimen, settings, tmp_path, manual_scale=100, marks=marks)
    with Image.open(dest) as exported:
        np.testing.assert_array_equal(np.asarray(exported.convert('RGB')), np.asarray(image))
    saved = json.loads(dest.with_suffix('.json').read_text(encoding='utf-8'))
    assert saved['annotations']['caption'] == '(b)'
    assert saved['annotation_boxes']['bar'] == list(bar)


def test_relative_placement_survives_crop_and_output_resize(specimen):
    marks = Annotations(bar=(.7, .35), caption='A', caption_pos=(.12, .8))
    for width in (0, 320, 1024):
        image, report = render(specimen, Settings(output_width=width, bar_nm=5000),
                               custom=(80, 10, 720, 430), manual_scale=100, marks=marks)
        for name, pos in [('bar', marks.bar), ('caption', marks.caption_pos)]:
            x, y, r, b = report['annotation_boxes'][name]
            assert 0 <= x < r <= image.width and 0 <= y < b <= image.height
            assert x == pytest.approx((image.width-r+x)*pos[0], abs=.5)
            assert y == pytest.approx((image.height-b+y)*pos[1], abs=.5)
        assert report['bar_pixels'] == round(50*image.width/640)


def test_caption_does_not_bypass_calibration_or_leak(specimen):
    marks = Annotations(caption='B')
    with pytest.raises(ValueError, match='没有可靠尺度'):
        render(specimen, Settings(), marks=marks)
    settings = Settings(add_bar=False)
    annotated, _ = render(specimen, settings, marks=marks)
    clean, report = render(specimen, settings)
    assert np.asarray(annotated).max() > np.asarray(clean).max()
    assert report['annotation_boxes'] == {}
    with pytest.raises(ValueError, match='图注'):
        render(specimen, settings, marks=replace(marks, caption='x'*120))


def test_zoomed_view_stays_inside_its_comparison_panel():
    image = Image.new('L', (800, 480), 76)
    left, top, tile = visible_tile(image, (-520, -120), (8, 8), (300, 0, 600, 420))
    assert (left, top, tile.size) == (300, 0, (300, 420))
    assert visible_tile(image, (800, 0), (2, 2), (0, 0, 500, 300)) is None
