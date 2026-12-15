import time
import link_state
import distance_vector


def _run(graph, title, initial):
    n = len(graph)

    # Link-State
    start = time.perf_counter()
    ls_tables, ls_iterations = link_state.calculate_all_tables(graph)
    ls_time = time.perf_counter() - start

    # Distance-Vector
    start = time.perf_counter()
    dv_tables, dv_rounds, dv_updates, dv_changes = \
        distance_vector.calculate_all_tables(graph)
    dv_time = time.perf_counter() - start

    # Link-State updates: at start every router floods its link-state
    # After a change, typically affected routers flood their updates.
    ls_updates = n * (n - 1) if initial else 2 * (n - 1)

    print(f"\n----- {title} -----")
    print(f"{'':30}{'Link-State':>14}{'Distance-Vector':>18}")
    print(f"{'Execution time (s)':30}{ls_time:>14.6f}{dv_time:>18.6f}")
    print(f"{'Iterations / rounds':30}{ls_iterations:>14}{dv_rounds:>18}")
    print(f"{'Updates exchanged':30}{ls_updates:>14}{dv_updates:>18}")
    print(f"{'Route entries changed':30}{'-':>14}{dv_changes:>18}")

    return ls_tables, dv_tables


def compare_algorithms(graph):
    return _run(graph, "PERFORMANCE COMPARISON (Initial)", True)


def measure_reconvergence(graph):
    return _run(graph, "RECONVERGENCE MEASUREMENT (After Topology Change)", False)


# Example of how you run the full simulation flow
if __name__ == "__main__":
    # 1. Load initial topology (make sure topology.txt exists)
    try:
        graph = link_state.load_topology()
        
        # 2. Run initial comparison
        compare_algorithms(graph)

        # 3. Modify topology (e.g., update a link cost or remove a link)
        # Replace 'R1' and 'R2' with actual router names from your topology.txt file
        print("\n[Simulating Topology Change: Updating a link cost...]")
        # link_state.update_link(graph, "R1", "R2", 50) 

        # 4. Measure reconvergence after the change
        # measure_reconvergence(graph)

    except FileNotFoundError:
        print("topology.txt not found. Please create a topology file to run the simulation.")