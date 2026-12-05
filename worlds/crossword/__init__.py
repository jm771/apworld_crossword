import base64
import dataclasses
from enum import Enum
import math
from typing import Optional
import zlib
import glob
import os
import argparse
from random import Random

from BaseClasses import Item, ItemClassification, Region, Tutorial


from worlds.AutoWorld import WebWorld, World
from worlds.crossword.Types import Clue, CrossLetter, ParsedPuz, SlotData

from .Items import CrosswordItem, item_table
from .Locations import MAX_N_CLUES, CrosswordLocation, get_location_id, location_table, get_location_name

from .Options import CrosswordOptions
from .puz_parser import parse_grid_layout, parse_puz

import yaml

from worlds.LauncherComponents import Component, components, Type as ComponentType
from Utils import open_filename, save_filename
from Generate import read_weights_yamls

class CrosswordWeb(WebWorld):
    tutorials = [
        # Tutorial(
        #     "Multiworld Setup Guide",
        #     "A guide to setting up Crossword. This guide covers single-player, multiworld, and website.",
        #     "English",
        #     "setup_en.md",
        #     "setup/en",
        #     ["jm771"],
        # )
    ]

def get_vibes(hope, madness):
    sub_vibes = [6, 12, 3, 81, 23]
    product = 1
    for vibe in sub_vibes:
        product *= vibe
    return int(f"{math.pow(product, 1/len(sub_vibes)):.0f}") * (-1) ** madness

def pick_puzzle(options: CrosswordOptions, random) -> bytes:
    if 1 != sum ([bool(options.puz_file_path.value), bool(options.puz_file_contents.value), bool(options.puzzle_library_glob.value)]):
        raise Exception("must provide exactly one of puz_file_path, puz_file_contents, or puzzle_library_glob")

    if options.puz_file_path.value:
        with open(options.puz_file_path.value, "rb") as f:
            return None, f.read()
    elif options.puz_file_contents.value:
        compressed_data = base64.b64decode(options.puz_file_contents.value)
        return None, zlib.decompress(compressed_data)
    else:
        choices = glob.glob(options.puzzle_library_glob.value)
        if len (choices) == 0:
            raise Exception(f"puzzle_library_glob {options.puzzle_library_glob.value} did not resolve to any files")
        
        if options.puzzle_library_record_path.value:
            if not os.path.exists(options.puzzle_library_record_path.value):
                # create file
                with open(options.puzzle_library_record_path.value, "a", encoding="utf-8"):
                    pass
            with open(options.puzzle_library_record_path.value, "r", encoding="utf-8") as f:
                exclude = {l.strip() for l in f}
        else:
            exclude = set()

        choices = [c for c in choices if os.path.basename(c) not in exclude]
        if len (choices) == 0:
            raise Exception(f"All puzzles in puzzle_library_glob {options.puzzle_library_glob.value} have been used (record file = {options.puzzle_library_record_path.value})")


        chosen_puzzle = random.choice(choices)
        with open(chosen_puzzle, "rb") as f:
            data = f.read()

        return chosen_puzzle, data

def maybe_mark_puzzle_used(options: CrosswordOptions, chosen_puzzle):
    # After we loaded the file
    if options.puzzle_library_record_path.value:
        with open(options.puzzle_library_record_path.value, "a", encoding="utf-8") as f:
            f.write(os.path.basename(chosen_puzzle) + "\n")        


def parse_puz_for_rando(data: bytes) -> ParsedPuz:
    clue_map, letter_list = parse_puz(data)
    cross_letters = [CrossLetter(clueid, index, letter) for letter, locs in letter_list for clueid, index in locs]
    clues = [Clue(clueid.direction, clueid.number, clueinfo.clue, clueinfo.answer) for clueid, clueinfo in clue_map.items()]
    return ParsedPuz(clues, cross_letters)

def get_perc(a, b):
    return (a * b + 99) // 100

class CrosswordWorld(World):
    """
    Solve a Crossword puzzle!
    """

    game: str = "Crossword"
    options_dataclass = CrosswordOptions

    web = CrosswordWeb()

    item_name_to_id = {name: data.code for name, data in item_table.items()}

    location_name_to_id = location_table

    ap_world_version = "0.0.0"

    parsed_crossword: Optional[ParsedPuz]
    grid_layout: Optional[dict]

    def generate_early(self):
        options: CrosswordOptions = self.options

        chosen_puzzle, data = pick_puzzle(options, self.random)
        self.chosen_puzzle = chosen_puzzle

        self.parsed_crossword = parse_puz_for_rando(data)
        self.grid_layout = parse_grid_layout(data)
        if options.cross_letter_generation.value == 1:
            all_cross_letters = [CrossLetter(clue.get_id(), i, letter) 
                                 for clue in self.parsed_crossword.clues
                                 for i, letter in enumerate(clue.answer)]
            self.parsed_crossword = dataclasses.replace(self.parsed_crossword, cross_letters=all_cross_letters)

        self.random.shuffle(self.parsed_crossword.clues)
        self.random.shuffle(self.parsed_crossword.cross_letters)

    def generate_output(self, output_directory: str) -> None:
        maybe_mark_puzzle_used(self.options, self.chosen_puzzle)

    def create_regions(self):        
        menu = Region("Menu", self.player, self.multiworld)

        # n_clues = len(self.parsed_crossword.clues)
    
        menu.locations = [CrosswordLocation(self.player, get_location_name(c.number, c.direction), get_location_id(c.number, c.direction), menu) for c in self.parsed_crossword.clues]
        n_starting = self.get_n_starting()

        n_clue_rewards, _ = self.get_reward_split()

        for i, loc in enumerate(menu.locations):
            if len(menu.locations) > n_starting:
                n_items_required = math.ceil((i - n_starting + 1) * n_clue_rewards / (len(menu.locations) - n_starting))
            else:
                n_items_required = 0
            loc.access_rule = lambda state, nitems=n_items_required: state.has("Clue Unlock", self.player, nitems) if n_items_required > 0 else lambda state: True
        
        # Change the victory location to an event and place the Victory item there.
        victory_location = CrosswordLocation(self.player, "VictoryLocation", None, menu)
        victory_location.place_locked_item(Item("Victory", ItemClassification.progression, None, self.player))
        victory_location.access_rule = lambda state, nitems=n_items_required: state.has("Clue Unlock", self.player, nitems)
        menu.locations += [victory_location]        
        self.multiworld.completion_condition[self.player] = lambda state: state.has("Victory", self.player)
        self.multiworld.regions += [menu]

    def get_reward_split(self):
        n_locations_for_items = len(self.parsed_crossword.clues)
        # Need to be able to put something other than clue unlock at victory location
        n_clue_locations = min(n_locations_for_items-1, max(1, get_perc(n_locations_for_items, self.options.clue_item_fraction.value)))
        n_cross_letter_locations = n_locations_for_items - n_clue_locations

        return n_clue_locations, n_cross_letter_locations

    def create_items(self):
        hope = 1
        vibes = get_vibes(hope, 7)
        
        n_clue_locations, n_cross_letter_locations = self.get_reward_split()

        self.multiworld.itempool += [self.create_item("Clue Unlock") for i in range (0 + vibes, n_clue_locations + vibes)]
        self.multiworld.itempool += [self.create_item("Cross Letter") for i in range (0, n_cross_letter_locations)]



    def create_item(self, name: str) -> Item:
        item_data = item_table[name]
        item = CrosswordItem(name, item_data.classification, item_data.code, self.player)
        return item


    def fill_slot_data(self):
        options: CrosswordOptions = self.options
        n_clue_locations, n_cross_letter_locations = self.get_reward_split()
        n_clue_unlocks = get_perc(len(self.parsed_crossword.clues), options.clue_alloc_percent.value) - self.get_n_starting()
        n_cross_letter_unlocks = get_perc(len(self.parsed_crossword.cross_letters), options.cross_letter_alloc_percent.value)

        clues_per_reward = (n_clue_unlocks / n_clue_locations) + 0.01
        cross_letters_per_reward = (n_cross_letter_unlocks / n_cross_letter_locations) + 0.01 if options.clue_item_fraction < 100 else 0

        slot_dataclass = SlotData(self.get_n_starting(), clues_per_reward, cross_letters_per_reward, self.parsed_crossword.clues, self.parsed_crossword.cross_letters,
                                 self.grid_layout, bool(options.show_grid.value))

        def dictfactory(data):
            return { k: v.value if isinstance(v, Enum) else v for k, v in data}

        return dataclasses.asdict(slot_dataclass, dict_factory=dictfactory)
    
    def get_n_starting(self):
        return max(1, get_perc(self.options.starting_percent.value, len(self.parsed_crossword.clues)))


# The options pick_puzzle_and_maybe_mark_used needs to resolve a puzzle; everything else
# in CrosswordOptions (letter/clue allocation etc.) is irrelevant to that choice.
PUZZLE_SOURCE_OPTIONS = ("puz_file_path", "puz_file_contents", "puzzle_library_glob", "puzzle_library_record_path")


def resolve_yaml():
    """
    Pick a single puzzle out of a player's puzzle_library_glob (recording it as used, same as
    generation would) and rewrite their yaml so puz_file_contents holds that puzzle directly.
    This makes a library-based yaml shareable/uploadable without the library folder itself.
    """
    YAML_TYPES = [("yaml", [".yaml", ".yml"])]

    input_path = open_filename("Open crossword YAML file", YAML_TYPES)
    if not input_path:
        return

    (document, ) = read_weights_yamls(input_path)

    random = Random()
    resolved_any = False

    if document.get("game") != CrosswordWorld.game:
        raise Exception(f"Game for yaml was not {CrosswordWorld.game}")

    crossword_options = document.setdefault(CrosswordWorld.game, {})

    options = argparse.Namespace()
    for option_key in PUZZLE_SOURCE_OPTIONS:
        option_cls = CrosswordOptions.type_hints[option_key]
        setattr(options, option_key, option_cls.from_any(crossword_options.get(option_key, option_cls.default)))

    chosen_puzzle, puzzle_bytes = pick_puzzle(options, random)
    base64_puzzle = base64.b64encode(zlib.compress(puzzle_bytes)).decode("ascii")

    for option_key in ("puz_file_path", "puzzle_library_glob", "puzzle_library_record_path"):
        crossword_options.pop(option_key, None)
    crossword_options["puz_file_contents"] = base64_puzzle
    resolved_any = True

    if not resolved_any:
        raise Exception(f"No {CrosswordWorld.game} document found in {input_path}")

    output_path = save_filename("Result crossword YAML file", YAML_TYPES)
    if not output_path:
        return

    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(document, f, sort_keys=False)

    maybe_mark_puzzle_used(options, chosen_puzzle)


components.append(
    Component(
        "Crossword Resolve Yaml",
        func=resolve_yaml,
        component_type=ComponentType.TOOL,
    )
)