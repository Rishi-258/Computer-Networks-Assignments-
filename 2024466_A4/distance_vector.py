def calculate_all_tables(graph):
    nodes = list(graph.keys())

    #Each router knows itself (0) and its directly connected neighbours.
    dist ={}
    next_hop ={}

    for router in nodes:
        dist[router] = {}
        next_hop[router] ={}

        for dest in nodes:
            dist[router][dest] = float('inf')
            next_hop[router][dest] =None
        dist[router][router] =0

        for neighbour, link_cost in graph[router].items():
            if link_cost != float('inf'):
                dist[router][neighbour] =link_cost
                next_hop[router][neighbour] = neighbour

    rounds = 0
    updates = 0         #distance vectors sent (one per link direction per rounds)
    route_changes = 0   #table entries that changed

    #Routers exchange distance information until no values change
    while True:
        old_dist = {
            router: dist[router].copy()
            for router in nodes
        }

        old_next_hop = {
            router: next_hop[router].copy()
            for router in nodes
        }

        updates += sum(len(graph[router]) for router in nodes)
        changed = False

        for router in nodes:
            for dest in nodes:
                if router == dest:
                    continue

                best_cost = old_dist[router][dest]
                best_hop = old_next_hop[router][dest]

                #Check every direct neighbour using the Bellman-Ford principle
                for neighbour, link_cost in graph[router].items():
                    new_cost = link_cost + old_dist[neighbour][dest]

                    if new_cost < best_cost:
                        best_cost = new_cost
                        best_hop = neighbour

                if best_cost < old_dist[router][dest] or best_hop != old_next_hop[router][dest]:
                    #Flag if cost or next hop changed
                    if best_cost != old_dist[router][dest]:
                        route_changes += 1
                    changed = True

                dist[router][dest] = best_cost
                next_hop[router][dest] = best_hop
        rounds += 1

        if not changed:
            break

    #Construct complete routing tables
    all_tables ={}

    for router in nodes:
        all_tables[router] = {}
        for dest in nodes:
            if router ==dest:
                hop="-"
            else:
                hop = next_hop[router][dest]
            all_tables[router][dest] = {
                "next_hop": hop,
                "cost": dist[router][dest]
            }

    return all_tables, rounds, updates, route_changes


def print_routing_tables(all_tables):
    for router, table in all_tables.items():
        print(f"\nRouting Table for Router {router}")
        print("Destination\tNext Hop\tCost")
        
        for dest, info in table.items():
            print(
                f"{dest}\t\t"
                f"{info['next_hop']}\t\t"
                f"{info['cost']}"
            )


def count_to_infinity_demo(infinity=16):
    """
    Topology: A --1-- B --1-- C.  Link B-C then fails.
    Demonstrates the classic Distance-Vector count-to-infinity problem.
    """
    graph = {"A": {"B": 1}, "B": {"A": 1, "C": 1}, "C": {"B": 1}}
    nodes = list(graph)

    dist = {r: {d: (0 if r == d else infinity) for d in nodes} for r in nodes}
    next_hop = {r: {d: (d if r != d else "-") for d in nodes} for r in nodes}

    def one_round():
        old_dist = {r: dist[r].copy() for r in nodes}
        old_hop = {r: next_hop[r].copy() for r in nodes}
        changed = False

        for r in nodes:
            for d in nodes:
                if r==d:
                    continue
                best_cost = infinity
                best_hop = None

                for n, c in graph[r].items():
                    new_cost = c + old_dist[n][d]
                    if new_cost <best_cost:
                        best_cost = new_cost
                        best_hop=n

                if best_cost > infinity:
                    best_cost = infinity

                if best_cost !=dist[r][d] or best_hop !=next_hop[r][d]:
                    dist[r][d] = best_cost
                    next_hop[r][d] = best_hop
                    changed = True
        return changed

    while one_round():
        pass

    print(f"Before failure: A->C (cost {dist['A']['C']},via {next_hop['A']['C']}),B->C (cost {dist['B']['C']},via {next_hop['B']['C']})")
    print(f"Link B-C fails (infinity = {infinity}).\n")

    # Simulate link failure between B and C
    del graph["B"]["C"]
    del graph["C"]["B"]

    rounds = 0
    print("Round   A->C (cost, hop)   B->C (cost, hop)")
    while True:
        changed = one_round()
        rounds += 1
        print(f"{rounds:>5}   {dist['A']['C']:>4} ({next_hop['A']['C']})       {dist['B']['C']:>4} ({next_hop['B']['C']})")
        if not changed or rounds > 20: # safety guard
            print("Reached max simulation depth / convergence.")
            break

    print(f"\nCost to C counted up to infinity ({infinity}) in {rounds} rounds.")
    print("A and B keep advertising paths to each other, causing the cost to incrementally loop upward.")