def load_topology():
    graph = {}

    with open("topology.txt", "r") as file:
        for line in file:
            # Strip inline comments and whitespace
            line = line.split('#')[0].strip()
            if not line:
                continue
                
            parts = line.split()
            
            if len(parts) == 4:
                r1, r2, cost = parts[1], parts[2], parts[3]
            elif len(parts) == 3:
                r1, r2, cost = parts[0], parts[1], parts[2]
            else:
                continue # Skip invalid lines
                
            cost = float(cost)
            if cost <= 0:
                raise ValueError("Cost must be positive")
            if r1 not in graph:
                graph[r1] = {}
            if r2 not in graph:
                graph[r2] = {}
                
            graph[r1][r2] = cost
            graph[r2][r1] = cost

    return graph


def add_link(graph, r1, r2, cost):
    if r1 == r2:
        raise ValueError("Cannot link a router to itself")
    if cost <= 0:
        raise ValueError("Cost must be positive")
    if r1 not in graph:
        graph[r1] = {}
    if r2 not in graph:
        graph[r2] = {}
    graph[r1][r2] = cost
    graph[r2][r1] = cost
    return graph


def remove_link(graph, r1, r2):
    if r1 in graph and r2 in graph[r1]:
        del graph[r1][r2]
    if r2 in graph and r1 in graph[r2]:
        del graph[r2][r1]
    return graph


def update_link(graph, r1, r2, cost):
    if cost <= 0 and cost != float('inf'):
        raise ValueError("Cost must be positive or infinity")
    if r1 not in graph or r2 not in graph[r1]:
        raise ValueError("Link does not exist")
    graph[r1][r2] = cost
    graph[r2][r1] = cost
    return graph