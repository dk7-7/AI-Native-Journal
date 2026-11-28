"""Media Intelligence evaluation over 20 labeled synthetic images."""

import asyncio
import io
from PIL import Image

from app.agents.media_agent import analyze_image_multimodal

LABELED_CASES = [
    ("red_sports_car_street.png", (210, 35, 35), ["red", "sports", "car"]),
    ("blue_ocean_waves.png", (30, 110, 200), ["blue", "ocean", "waves"]),
    ("green_forest_canopy.png", (40, 140, 60), ["green", "forest", "canopy"]),
    ("yellow_sunflower_field.png", (230, 200, 40), ["yellow", "sunflower", "field"]),
    ("modern_office_architecture.png", (180, 180, 190), ["modern", "office", "architecture"]),
    ("mountain_snow_peak.png", (235, 240, 245), ["mountain", "snow", "peak"]),
    ("desert_sand_dunes.png", (215, 175, 110), ["desert", "sand", "dunes"]),
    ("espresso_coffee_cup.png", (90, 55, 35), ["espresso", "coffee", "cup"]),
    ("city_night_skyline.png", (25, 30, 55), ["city", "night", "skyline"]),
    ("solar_panel_farm.png", (35, 70, 130), ["solar", "panel", "farm"]),
    ("wind_turbine_hill.png", (200, 220, 235), ["wind", "turbine", "hill"]),
    ("library_wooden_bookshelf.png", (120, 80, 45), ["library", "wooden", "bookshelf"]),
    ("laptop_code_desk.png", (60, 65, 75), ["laptop", "code", "desk"]),
    ("electric_train_station.png", (160, 165, 170), ["electric", "train", "station"]),
    ("botanical_garden_leaf.png", (55, 150, 75), ["botanical", "garden", "leaf"]),
    ("ceramic_pottery_vase.png", (190, 135, 100), ["ceramic", "pottery", "vase"]),
    ("bridge_river_sunset.png", (220, 115, 70), ["bridge", "river", "sunset"]),
    ("bicycle_park_path.png", (80, 135, 85), ["bicycle", "park", "path"]),
    ("minimalist_studio_chair.png", (210, 205, 195), ["minimalist", "studio", "chair"]),
    ("server_rack_datacenter.png", (40, 45, 55), ["server", "rack", "datacenter"]),
]


async def run_media_eval() -> dict:
    overlaps = []
    desc_ok = 0
    for fname, color, expected_tags in LABELED_CASES:
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), color=color).save(buf, format="PNG")
        res = await analyze_image_multimodal(
            buf.getvalue(), "image/png", ["Technology", "Design", "Nature"], filename=fname
        )
        got = {t.lower() for t in res.tags}
        exp = {t.lower() for t in expected_tags}
        overlap = len(got & exp) / max(len(exp), 1)
        overlaps.append(overlap)
        if res.description and len(res.description.split()) <= 40:
            desc_ok += 1
    avg_overlap = round(sum(overlaps) / len(overlaps), 3)
    return {
        "cases": len(LABELED_CASES),
        "avg_tag_overlap": avg_overlap,
        "description_quality_pass_rate": round(desc_ok / len(LABELED_CASES), 3),
    }


if __name__ == "__main__":
    print(asyncio.run(run_media_eval()))
