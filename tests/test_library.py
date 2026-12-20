from pathlib import Path

from gamedeck.config import System
from gamedeck.library import clean_title, scan_system, search


def make_system(root: Path, exts) -> System:
    return System(id="t", name="T", short="T", maker="", year=0, color=(0, 0, 0),
                  rom_dir=root, extensions=tuple(exts), command="x {rom}")


def test_clean_title():
    assert clean_title("Super Mario Bros. 3 (USA) (Rev 1) [!]") == "Super Mario Bros. 3"
    assert clean_title("Legend of Zelda, The - A Link to the Past (USA)") == "The Legend of Zelda - A Link to the Past"
    assert clean_title("(Prototype)") == "(Prototype)"
    assert clean_title("Some_Game") == "Some Game"


def test_scan_filters_sorts_and_recurses(tmp_path):
    (tmp_path / "sub").mkdir()
    for name in ["zeta (USA).nes", "Alpha.NES", "sub/beta.nes", "readme.txt", ".hidden.nes"]:
        (tmp_path / name).touch()
    games = scan_system(make_system(tmp_path, [".nes"]))
    assert [g.title for g in games] == ["Alpha", "beta", "zeta"]


def test_cue_and_m3u_hide_their_parts(tmp_path):
    (tmp_path / "Game (Disc 1).cue").write_text('FILE "Game (Disc 1).bin" BINARY\n')
    (tmp_path / "Game (Disc 2).cue").write_text('FILE "Game (Disc 2).bin" BINARY\n')
    (tmp_path / "Game.m3u").write_text("Game (Disc 1).cue\nGame (Disc 2).cue\n")
    (tmp_path / "Other.cue").write_text('FILE "Other.bin" BINARY\n')
    games = scan_system(make_system(tmp_path, [".cue", ".m3u", ".bin"]))
    assert sorted(g.path.name for g in games) == ["Game.m3u", "Other.cue"]


def test_duplicate_titles_keep_region(tmp_path):
    (tmp_path / "Pong (USA).a26").touch()
    (tmp_path / "Pong (Europe).a26").touch()
    names = [g.title for g in scan_system(make_system(tmp_path, [".a26"]))]
    assert names == ["Pong (Europe)", "Pong (USA)"]


def test_missing_dir_is_empty(tmp_path):
    assert scan_system(make_system(tmp_path / "nope", [".nes"])) == []


def test_search_all_words_any_order(tmp_path):
    for n in ["Super Mario World.sfc", "Mario Kart.sfc", "Super Metroid.sfc"]:
        (tmp_path / n).touch()
    games = scan_system(make_system(tmp_path, [".sfc"]))
    assert [g.title for g in search(games, "mario")] == ["Mario Kart", "Super Mario World"]
    assert [g.title for g in search(games, "world SUPER")] == ["Super Mario World"]
    assert len(search(games, "  ")) == 3


def test_psp_eboot_named_after_folder(tmp_path):
    (tmp_path / "CrossCraft-Classic").mkdir()
    (tmp_path / "CrossCraft-Classic" / "EBOOT.PBP").touch()
    (tmp_path / "Other Game.pbp").touch()
    games = scan_system(make_system(tmp_path, [".pbp"]))
    assert [g.title for g in games] == ["CrossCraft-Classic", "Other Game"]


def test_numbers_sort_naturally(tmp_path):
    from gamedeck.library import Game
    names = ["Mega Man 10", "Mega Man 2", "Mega Man", "Mega Man 3"]
    games = sorted((Game(tmp_path / n, n) for n in names), key=lambda g: g.order)
    assert [g.title for g in games] == ["Mega Man", "Mega Man 2", "Mega Man 3", "Mega Man 10"]
