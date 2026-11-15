from dataclasses import dataclass

from Options import Choice, FreeText, PerGameCommonOptions, Range, Toggle

class PuzzleFilePath(FreeText):
    """
    Path to the puz file to use in generation. Exclusive with PuzzleBase64FileContents and Library options
    """
    pass

class PuzzleBase64FileContents(FreeText):
    """
    Base64 encoded contents of a .puz file to us in generation. Helpful if providing your yaml
    to someone else to run the game. Can be generated at https://jm771.github.io/ap_crossword_yaml_puz/
    Exclusive with PuzzleFilePath and Library options
    """
    pass

class PuzzleLibraryGlob(FreeText):
    """
    Glob to several puzzle files to pick one at random from.
    E.g. "C:/MyCrosswords/*.puz"
    Exclusive with PuzzleFilePath and PuzzleBase64FileContents
    """
    pass

class PuzzleLibraryRecordPath(FreeText):
    """
    Requires PuzzleLibraryGlob
    Path to the Library Record File
    The Library Record file stores file names of puzzles already used in generation to avoid repeats.
    If not supplied then used puzzles wont be recorded
    Can specify a different record file per yaml to support keeping track for different players.  
    """
    pass

class LetterAllocPercent(Range):
    """
    Option to have redundancy or defecit in how many letters are available in the multiworld.
    E.g. 80% means 100% of letter items only get 80% of letters
    125% means only 80% of letter items are required to get 100% of letters
    """
    default = 100
    range_start = 0
    range_end = 9999999

# Whether clients show the grid while playing (it's always sent so clients can show it at the end)
class ShowGrid(Toggle):
    """
    TODO: No Merge - either make clear wolf's client only or try something different
    Show the crossword grid while playing, so you can see where answers cross.
    This makes the game a lot easier, since crossings give away letters on top of the Cross Letter items.
    Off: clues only during play; clients can still show the grid once the puzzle is solved.
    """
    display_name = "Show Grid"

class StartingPercent(Range):
    """
    What percentage of clues to start the game with
    """
    default = 10
    range_start = 1 #At least one clue is required
    range_end = 100

# Option to overallocate how many clues are in the multiworld
# (This applies to non-starting clues)
class ClueAllocPercent(Range):
    """
    Option to have redundancy in how many clues are available in the multiworld.
    E.g. 125% means only 80% of clue items are required to get 100% of clues
    """
    default = 120
    range_start = 100
    range_end = 9999999


class ClueItemFraction(Range):
    """
    The fraction of generated items that should be clues (vs letters)
    """
    default = 20
    range_start = 1
    range_end = 100
    

class CrossLetterGeneration(Choice):
    """
    in_puzzle: Only letters that are checked (included in both a cross and down clue)
    are included in letter generation
    all: All letters in the crossword are included in letter generation
    N.B. In American style crosswords all letters are checked and this makes no difference
    This does make a difference in british style crosswords. 
    """
    option_in_puzzle = 0
    option_all = 1
    default = 0
    


@dataclass
class CrosswordOptions(PerGameCommonOptions):
    cross_letter_generation: CrossLetterGeneration
    cross_letter_alloc_percent: LetterAllocPercent
    starting_percent: StartingPercent
    clue_alloc_percent: ClueAllocPercent
    clue_item_fraction: ClueItemFraction

    show_grid: ShowGrid
    
    puz_file_path: PuzzleFilePath
    puz_file_contents: PuzzleBase64FileContents
    puzzle_library_glob: PuzzleLibraryGlob
    puzzle_library_record_path: PuzzleLibraryRecordPath



 