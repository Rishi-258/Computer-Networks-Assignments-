import topology
import link_state
import distance_vector
import performance


def changed_routers(old_tables, new_tables):
    changed = {}
    for router, table in new_tables.items():
        if router not in old_tables or old_tables[router] != table:
            changed[router] = table
    return changed


def main():
    # Load initial network
    graph = topology.load_topology()

    print("Initial Network:")
    print(graph)

    # Performance is printed first, then the tables
    ls_tables, dv_tables = performance.compare_algorithms(graph)

    print("\n========== LINK STATE ==========")
    link_state.print_routing_tables(ls_tables)

    print("\n========== DISTANCE VECTOR ==========")
    distance_vector.print_routing_tables(dv_tables)

    # Allow topology changes
    while True:

        print("\n----- TOPOLOGY MENU -----")
        print("1. Add Link")
        print("2. Remove Link")
        print("3. Update Link Cost")
        print("4. Fail Link (cost = infinity)")
        print("5. Count-to-Infinity Demo")
        print("6. Exit")

        choice = input("Enter your choice: ")

        try:
            if choice == "1":
                r1 = input("Enter first router: ")
                r2 = input("Enter second router: ")
                cost = float(input("Enter link cost: "))
                topology.add_link(graph, r1, r2, cost)

            elif choice == "2":
                r1 = input("Enter first router: ")
                r2 = input("Enter second router: ")
                topology.remove_link(graph, r1, r2)

            elif choice == "3":
                r1 = input("Enter first router: ")
                r2 = input("Enter second router: ")
                cost = float(input("Enter new link cost: "))
                topology.update_link(graph, r1, r2, cost)

            elif choice == "4":
                r1 = input("Enter first router: ")
                r2 = input("Enter second router: ")
                topology.update_link(graph, r1, r2, float('inf'))

            elif choice == "5":
                distance_vector.count_to_infinity_demo()
                continue

            elif choice == "6":
                print("Exiting...")
                break

            else:
                print("Invalid choice.")
                continue

        except ValueError as e:
            print("Error:", e)
            continue

        print("\nUpdated Network:")
        print(graph)

        # Keep the previous tables so we can see what changed
        old_ls_tables = ls_tables
        old_dv_tables = dv_tables

        # Recalculate routing tables and measure reconvergence
        ls_tables, dv_tables = performance.measure_reconvergence(graph)

        ls_changed = changed_routers(old_ls_tables, ls_tables)
        dv_changed = changed_routers(old_dv_tables, dv_tables)

        print("\n========== UPDATED LINK STATE ==========")
        if ls_changed:
            print("Routers with changed tables:", ", ".join(ls_changed))
            link_state.print_routing_tables(ls_changed)
        else:
            print("No routing table changed.")

        print("\n========== UPDATED DISTANCE VECTOR ==========")
        if dv_changed:
            print("Routers with changed tables:", ", ".join(dv_changed))
            distance_vector.print_routing_tables(dv_changed)
        else:
            print("No routing table changed.")


if __name__ == "__main__":
    main()