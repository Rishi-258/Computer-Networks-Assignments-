import heapq

def dijkstra(graph, source):
    dist = {}
    prev = {}
    visited = set()
    iterations = 0

    for node in graph:
        dist[node] = float('inf')
        prev[node] = None

    dist[source] = 0
    pq = [(0, source)]

    while pq:
        curr_dist, u = heapq.heappop(pq)

        if u in visited:
            continue

        iterations += 1
        visited.add(u)

        for v, weight in graph[u].items():
            if v not in visited:
                new_dist = curr_dist + weight

                if new_dist < dist[v]:
                    dist[v] = new_dist
                    prev[v] = u
                    heapq.heappush(pq, (new_dist, v))

    return dist, prev, iterations


def get_next_hops(source, dist, prev):
    next_hop = {}

    for dest in dist:
        if dest ==source:
            next_hop[dest] ="-"
        elif dist[dest] ==float('inf'):
            next_hop[dest] = None
        else:
            current =dest

            while prev[current] != source:
                current = prev[current]
            next_hop[dest] = current

    return next_hop


def calculate_all_tables(graph):
    all_tables = {}
    total_iterations = 0

    for source in graph:
        dist, prev, iterations =dijkstra(graph, source)
        total_iterations +=iterations

        next_hop =get_next_hops(source, dist, prev)
        all_tables[source] ={}

        for dest in graph:
            all_tables[source][dest] = {
                "next_hop": next_hop[dest],
                "cost": dist[dest]
            }

    return all_tables,total_iterations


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