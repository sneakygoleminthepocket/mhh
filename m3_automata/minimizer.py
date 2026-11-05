"""
m3_automata/minimizer.py
Task 3.2B: Minimize the product DFA; report pre-/post-minimization state counts
and Myhill-Nerode justification.
"""

from __future__ import annotations

import argparse
from collections import deque
import itertools
import json
from pathlib import Path
import random
import sys
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

# Import required functions from product_dfa
try:
    from m3_automata.product_dfa import (
        EXPECTED_ALPHABET,
        validate_dfa,
        load_dfa,
        format_state_tuple,
        build_product_dfa,
        dfa_accepts,
    )
except ImportError:
    from product_dfa import (
        EXPECTED_ALPHABET,
        validate_dfa,
        load_dfa,
        format_state_tuple,
        build_product_dfa,
        dfa_accepts,
    )

DEFAULT_RESULT_OUTPUT = PROJECT_ROOT / "m3_automata" / "minimization.json"
DEFAULT_SCHEDULES_PATH = PROJECT_ROOT / "m3_automata" / "schedule_encoding.json"


# =============================================================================
# 1. REACHABILITY AND PARTITION REFINEMENT (MOORE'S ALGORITHM)
# =============================================================================

def get_reachable_states(dfa: Dict[str, Any]) -> List[str]:
    """Return all states reachable from start state using BFS."""
    start = dfa["start"]
    transitions = dfa["transitions"]
    alphabet = dfa["alphabet"]

    visited: Set[str] = {start}
    queue: deque[str] = deque([start])

    while queue:
        curr = queue.popleft()
        for sym in alphabet:
            nxt = transitions[curr][sym]
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    return sorted(visited)


def minimize_dfa(
    dfa: Dict[str, Any],
    state_prefix: str = "m",
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Minimize a DFA using Moore's Partition Refinement Algorithm.
    
    Args:
        dfa: Input DFA dictionary conforming to standard schema.
        state_prefix: Prefix used for naming minimized states (default: 'm').
        
    Returns:
        (minimized_dfa, stats_dict)
    """
    validate_dfa(dfa, name="Input_DFA_To_Minimize")

    alphabet = list(dfa["alphabet"])
    start = dfa["start"]
    all_states = list(dfa["states"])
    accepting_set = set(dfa["accepting"])
    transitions = dfa["transitions"]

    # Step 1: Reachable states elimination
    reachable_states = get_reachable_states(dfa)
    unreachable_states = sorted(set(all_states) - set(reachable_states))

    acc_reachable = [s for s in reachable_states if s in accepting_set]
    non_acc_reachable = [s for s in reachable_states if s not in accepting_set]

    # Step 2: Initial partition P0 = { Accepting, Non-Accepting }
    partition: List[List[str]] = []
    if acc_reachable:
        partition.append(acc_reachable)
    if non_acc_reachable:
        partition.append(non_acc_reachable)

    def state_to_block_id(part: List[List[str]]) -> Dict[str, int]:
        mapping = {}
        for b_idx, block in enumerate(part):
            for st in block:
                mapping[st] = b_idx
        return mapping

    # Step 3: Iterative Partition Refinement
    iteration = 0
    while True:
        iteration += 1
        b_map = state_to_block_id(partition)
        new_partition: List[List[str]] = []
        changed = False

        for block in partition:
            if len(block) <= 1:
                new_partition.append(block)
                continue

            # Group states by target block signature for each symbol in alphabet
            signature_groups: Dict[Tuple[int, ...], List[str]] = {}
            for st in block:
                sig = tuple(b_map[transitions[st][sym]] for sym in alphabet)
                signature_groups.setdefault(sig, []).append(st)

            if len(signature_groups) > 1:
                changed = True
                for group in signature_groups.values():
                    new_partition.append(sorted(group))
            else:
                new_partition.append(block)

        partition = new_partition
        if not changed:
            break

    # Step 4: Deterministic naming and construction of Minimized DFA
    # Order blocks: block containing start state first (m0), then others sorted by first element
    partition.sort(key=lambda blk: (start not in blk, blk[0]))

    state_name_map: Dict[str, str] = {}
    equivalence_classes: Dict[str, List[str]] = {}

    for idx, block in enumerate(partition):
        min_state_name = f"{state_prefix}{idx}"
        equivalence_classes[min_state_name] = sorted(block)
        for original_state in block:
            state_name_map[original_state] = min_state_name

    min_states: List[str] = [f"{state_prefix}{idx}" for idx in range(len(partition))]
    min_start: str = state_name_map[start]
    min_accepting: List[str] = []
    min_transitions: Dict[str, Dict[str, str]] = {}

    for idx, block in enumerate(partition):
        min_state = f"{state_prefix}{idx}"
        representative = block[0]

        if representative in accepting_set:
            min_accepting.append(min_state)

        min_transitions[min_state] = {}
        for sym in alphabet:
            target_original = transitions[representative][sym]
            min_transitions[min_state][sym] = state_name_map[target_original]

    minimized_dfa = {
        "states": min_states,
        "alphabet": alphabet,
        "start": min_start,
        "accepting": min_accepting,
        "transitions": min_transitions,
    }

    validate_dfa(minimized_dfa, name="Minimized_DFA")

    # Step 5: Statistics
    cartesian_count = len(all_states)
    reach_count = len(reachable_states)
    min_count = len(min_states)

    reduction_from_reachable = (1.0 - (min_count / reach_count)) * 100.0 if reach_count > 0 else 0.0
    reduction_from_cartesian = (1.0 - (min_count / cartesian_count)) * 100.0 if cartesian_count > 0 else 0.0

    stats = {
        "pre_states_total": cartesian_count,
        "pre_states_reachable": reach_count,
        "pre_states_unreachable": len(unreachable_states),
        "unreachable_states": unreachable_states,
        "pre_accepting_reachable": len(acc_reachable),
        "post_states_minimized": min_count,
        "post_accepting_minimized": len(min_accepting),
        "reduction_from_reachable_pct": round(reduction_from_reachable, 2),
        "reduction_from_total_pct": round(reduction_from_cartesian, 2),
        "refinement_iterations": iteration,
        "equivalence_classes": equivalence_classes,
    }

    return minimized_dfa, stats


# =============================================================================
# 2. MYHILL-NERODE JUSTIFICATION (WITNESS SUFFIXES)
# =============================================================================

def find_distinguishing_string(
    dfa: Dict[str, Any],
    state_a: str,
    state_b: str,
    max_depth: int = 15,
) -> Optional[str]:
    """
    Find shortest witness suffix w in Sigma* such that:
    delta*(state_a, w) in F <=> delta*(state_b, w) not in F.
    Uses BFS over state pairs.
    """
    transitions = dfa["transitions"]
    accepting = set(dfa["accepting"])
    alphabet = dfa["alphabet"]

    # Base case: epsilon string
    if (state_a in accepting) != (state_b in accepting):
        return ""

    queue: deque[Tuple[str, str, str]] = deque([(state_a, state_b, "")])
    visited: Set[Tuple[str, str]] = {tuple(sorted((state_a, state_b)))}

    while queue:
        sa, sb, path = queue.popleft()
        if len(path) >= max_depth:
            continue

        for sym in alphabet:
            nxt_a = transitions[sa][sym]
            nxt_b = transitions[sb][sym]
            new_path = path + sym

            if (nxt_a in accepting) != (nxt_b in accepting):
                return new_path

            pair_key = tuple(sorted((nxt_a, nxt_b)))
            if pair_key not in visited:
                visited.add(pair_key)
                queue.append((nxt_a, nxt_b, new_path))

    return None


def generate_myhill_nerode_justification(
    minimized_dfa: Dict[str, Any],
    equivalence_classes: Dict[str, List[str]],
) -> Dict[str, Any]:
    """
    Generate complete Myhill-Nerode justification with pairwise distinguishing
    witnesses for every distinct state pair in the minimized DFA.
    """
    min_states = minimized_dfa["states"]
    witnesses: Dict[str, Dict[str, Any]] = {}

    for s1, s2 in itertools.combinations(min_states, 2):
        pair_name = f"{s1} vs {s2}"
        dist_str = find_distinguishing_string(minimized_dfa, s1, s2)

        if dist_str is None:
            raise RuntimeError(f"States {s1} and {s2} cannot be distinguished! Minimization is incomplete.")

        # Trace endpoints on witness string
        curr1 = s1
        curr2 = s2
        for ch in dist_str:
            curr1 = minimized_dfa["transitions"][curr1][ch]
            curr2 = minimized_dfa["transitions"][curr2][ch]

        acc_set = set(minimized_dfa["accepting"])
        witnesses[pair_name] = {
            "distinguishing_suffix": dist_str,
            "suffix_length": len(dist_str),
            f"{s1}_reaches": curr1,
            f"{s1}_accepted": curr1 in acc_set,
            f"{s2}_reaches": curr2,
            f"{s2}_accepted": curr2 in acc_set,
        }

    justification_text = (
        "According to the Myhill-Nerode Theorem, a language L is regular if and only if the "
        "equivalence relation ~_L has a finite index, and the number of states in any minimal DFA "
        "accepting L is exactly equal to the index of ~_L. Here, each state of the minimized DFA "
        "corresponds to a unique equivalence class under ~_L. For every pair of distinct states, "
        "we provide an explicit distinguishing witness suffix z in Sigma* such that exactly one state "
        "transitions to an accepting state upon reading z. This proves that no two states can be merged, "
        "establishing absolute minimality and uniqueness up to isomorphism."
    )

    return {
        "theorem_statement": justification_text,
        "nerode_index": len(min_states),
        "equivalence_classes": equivalence_classes,
        "pairwise_distinguishing_witnesses": witnesses,
    }


# =============================================================================
# 3. COMPREHENSIVE EQUIVALENCE VERIFIER
# =============================================================================

def verify_minimization_equivalence(
    original_dfa: Dict[str, Any],
    minimized_dfa: Dict[str, Any],
    schedules_path: Optional[Path] = DEFAULT_SCHEDULES_PATH,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Verify that the minimized DFA accepts the exact same language as the original DFA.
    Tests:
    1. Exhaustive check of all strings up to length 5.
    2. 2000 random strings of length 27.
    3. All real schedule strings from schedule_encoding.json (if present).
    """
    alphabet = original_dfa["alphabet"]
    rng = random.Random(seed)
    test_strings: Set[str] = set()

    # 1. Exhaustive short strings (length 0..5 => 1365 strings)
    for length in range(0, 6):
        for comb in itertools.product(alphabet, repeat=length):
            test_strings.add("".join(comb))

    # 2. Random 27-day strings
    for _ in range(2000):
        test_strings.add("".join(rng.choices(alphabet, k=27)))

    # 3. Real schedule strings
    real_checked = 0
    real_accepted = 0
    if schedules_path and Path(schedules_path).exists():
        try:
            with open(schedules_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            sched_map = data.get("schedules", data)
            if isinstance(sched_map, dict):
                for sched_str in sched_map.values():
                    if isinstance(sched_str, str):
                        test_strings.add(sched_str)
                        real_checked += 1
                        if dfa_accepts(minimized_dfa, sched_str):
                            real_accepted += 1
        except Exception as e:
            print(f"[!] Warning: Could not read schedule file {schedules_path}: {e}")

    # Cross-check acceptance on both DFAs
    mismatches: List[str] = []
    accepted_count = 0
    for w in test_strings:
        orig_acc = dfa_accepts(original_dfa, w)
        min_acc = dfa_accepts(minimized_dfa, w)
        if min_acc:
            accepted_count += 1
        if orig_acc != min_acc:
            mismatches.append(w)

    return {
        "valid": len(mismatches) == 0,
        "total_tested_strings": len(test_strings),
        "accepted_strings": accepted_count,
        "rejected_strings": len(test_strings) - accepted_count,
        "mismatches": mismatches,
        "real_schedules_checked": real_checked,
        "real_schedules_accepted": real_accepted,
    }


# =============================================================================
# 4. PIPELINE RUNNER & JSON EXPORT
# =============================================================================

def run_minimization_pipeline(
    dfa_paths: Optional[Sequence[Path | str]] = None,
    product_dfa_path: Optional[Path | str] = None,
    result_output_path: Path | str = DEFAULT_RESULT_OUTPUT,
    schedules_path: Optional[Path | str] = DEFAULT_SCHEDULES_PATH,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Execute full Task 3.2B workflow:
    1. Load component DFAs or existing Product DFA.
    2. Build Product DFA (if component DFAs given).
    3. Minimize using Moore's Partition Refinement.
    4. Generate Myhill-Nerode Justification & distinguishing witnesses.
    5. Verify equivalence against test strings and real schedule data.
    6. Export formatted JSON results.
    """
    component_metadata: List[Dict[str, Any]] = []
    base_product_dfa: Dict[str, Any]
    pre_stats: Dict[str, Any]

    if product_dfa_path and Path(product_dfa_path).exists():
        print(f"[*] Loading existing Product DFA from: {product_dfa_path}")
        base_product_dfa = load_dfa(str(product_dfa_path))
        pre_stats = {
            "individual_state_counts": [len(base_product_dfa["states"])],
            "product_states": len(base_product_dfa["states"]),
            "reachable_product_states": len(get_reachable_states(base_product_dfa)),
        }
    else:
        # Determine component DFAs
        if not dfa_paths:
            # Look for default DFAs in m3_automata
            candidates = [
                PROJECT_ROOT / "m3_automata" / "dfa_1.json",
                PROJECT_ROOT / "m3_automata" / "dfa_night_rest.json",
                PROJECT_ROOT / "m3_automata" / "dfa_max_5_workdays_7day_window.json",
            ]
            dfa_paths = [p for p in candidates if p.exists()]
            if not dfa_paths:
                # If dfa_night_rest.json exists, at least use it
                fallback = PROJECT_ROOT / "m3_automata" / "dfa_night_rest.json"
                if fallback.exists():
                    dfa_paths = [fallback]

        if not dfa_paths:
            raise FileNotFoundError(
                "No DFAs found to minimize. Please provide either component DFAs via --dfas "
                "or an existing product DFA via --product-dfa."
            )

        print(f"[*] Loading {len(dfa_paths)} component DFA(s)...")
        loaded_dfas = []
        for p in dfa_paths:
            d = load_dfa(str(p))
            loaded_dfas.append(d)
            component_metadata.append({
                "path": str(p),
                "state_count": len(d["states"]),
                "accepting_count": len(d["accepting"]),
            })

        if len(loaded_dfas) >= 2:
            print(f"[*] Building Product DFA from {len(loaded_dfas)} automata...")
            base_product_dfa, pre_stats = build_product_dfa(loaded_dfas, reachable_only=False)
        else:
            # Single DFA passed directly
            base_product_dfa = loaded_dfas[0]
            reach = get_reachable_states(base_product_dfa)
            pre_stats = {
                "individual_state_counts": [len(base_product_dfa["states"])],
                "product_states": len(base_product_dfa["states"]),
                "reachable_product_states": len(reach),
                "unreachable_product_states": len(base_product_dfa["states"]) - len(reach),
                "accepting_full_states": len(base_product_dfa["accepting"]),
                "accepting_reachable_states": sum(1 for s in reach if s in set(base_product_dfa["accepting"])),
            }

    # Step 2: Minimize
    print("[*] Performing DFA minimization via Moore's Partition Refinement...")
    minimized_dfa, min_stats = minimize_dfa(base_product_dfa)

    # Step 3: Myhill-Nerode Justification
    print("[*] Generating Myhill-Nerode equivalence classes and distinguishing witnesses...")
    myhill_nerode = generate_myhill_nerode_justification(
        minimized_dfa,
        min_stats["equivalence_classes"],
    )

    # Step 4: Verification
    print("[*] Verifying language equivalence...")
    verification = verify_minimization_equivalence(
        original_dfa=base_product_dfa,
        minimized_dfa=minimized_dfa,
        schedules_path=Path(schedules_path) if schedules_path else None,
        seed=seed,
    )

    # Step 5: Assemble packaged JSON result
    result_data = {
        "metadata": {
            "module": "m3_automata",
            "task": "3.2B Minimize the product DFA; report pre-/post-minimization state counts and Myhill-Nerode justification",
            "seed": seed,
            "component_dfas": component_metadata,
        },
        "pre_minimization": {
            "individual_state_counts": pre_stats.get("individual_state_counts", []),
            "cartesian_product_states": min_stats["pre_states_total"],
            "reachable_states": min_stats["pre_states_reachable"],
            "unreachable_states": min_stats["pre_states_unreachable"],
            "accepting_reachable_states": min_stats["pre_accepting_reachable"],
        },
        "post_minimization": {
            "minimized_states_count": min_stats["post_states_minimized"],
            "minimized_accepting_count": min_stats["post_accepting_minimized"],
            "reduction_from_cartesian_pct": min_stats["reduction_from_total_pct"],
            "reduction_from_reachable_pct": min_stats["reduction_from_reachable_pct"],
            "refinement_iterations": min_stats["refinement_iterations"],
        },
        "myhill_nerode": myhill_nerode,
        "verification": verification,
        "minimized_dfa": minimized_dfa,
    }

    # Save the requested state-count summary to JSON.
    result_path = Path(result_output_path)
    result_path.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "product_states": min_stats["pre_states_total"],
        "minimized_states": min_stats["post_states_minimized"],
    }
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"[+] Saved minimization state counts to: {result_path}")

    # Print summary
    print("===================================================================")
    print(f"[*] TASK 3.2B SUMMARY : {'PASSED (EQUIVALENT)' if verification['valid'] else 'FAILED'}")
    print("===================================================================")
    print(f" [+] Full Product States (Cartesian) : {min_stats['pre_states_total']}")
    print(f" [+] Reachable Product States (BFS)  : {min_stats['pre_states_reachable']}")
    print(f" [+] Unreachable States Pruned       : {min_stats['pre_states_unreachable']}")
    print(f" [+] Minimized DFA States            : {min_stats['post_states_minimized']}")
    print(f" [+] State Reduction vs Cartesian    : {min_stats['reduction_from_total_pct']}%")
    print(f" [+] State Reduction vs Reachable    : {min_stats['reduction_from_reachable_pct']}%")
    print(f" [+] Myhill-Nerode Index             : {myhill_nerode['nerode_index']}")
    print(f" [+] Total Verification Strings      : {verification['total_tested_strings']}")
    print(f" [+] Mismatches                      : {len(verification['mismatches'])}")
    if verification.get("real_schedules_checked", 0) > 0:
        print(f" [+] Real Schedules Accepted         : {verification['real_schedules_accepted']}/{verification['real_schedules_checked']}")
    print("===================================================================")

    return result_data


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Task 3.2B: Minimize Product DFA and Generate Myhill-Nerode Justification."
    )
    parser.add_argument(
        "--dfas",
        nargs="+",
        type=Path,
        default=None,
        help="Paths to component DFAs to intersect and minimize.",
    )
    parser.add_argument(
        "--product-dfa",
        type=Path,
        default=None,
        help="Path to an existing product DFA JSON to minimize directly.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_RESULT_OUTPUT,
        help="Path to save the JSON result report.",
    )
    parser.add_argument(
        "--schedules",
        type=Path,
        default=DEFAULT_SCHEDULES_PATH,
        help="Path to schedule_encoding.json for real data testing.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for string generation.",
    )
    args = parser.parse_args()

    # Load seed if not specified
    seed_val = args.seed
    if seed_val is None:
        seed_file = PROJECT_ROOT / "data" / "seed.txt"
        if seed_file.exists():
            try:
                seed_val = int(seed_file.read_text(encoding="utf-8").strip())
            except ValueError:
                seed_val = 42
        else:
            seed_val = 42

    run_minimization_pipeline(
        dfa_paths=args.dfas,
        product_dfa_path=args.product_dfa,
        result_output_path=args.output,
        schedules_path=args.schedules,
        seed=seed_val,
    )


if __name__ == "__main__":
    main()
