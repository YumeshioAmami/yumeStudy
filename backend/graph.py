from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import or_

from . import contracts as c
from . import store as db

router = APIRouter(prefix="/topics/{topic_id}")


def scoped(tx, table, topic_id, identifier):
    return db.get(tx, table, identifier, table.c.topic_id == topic_id)


def mastery_items(items):
    return [{"id": item["id"], "content": item["content"], "mastery": item.get("mastery", 0)}
            for item in items]


def node_view(node):
    items = mastery_items(node["items"])
    return {**node, "items": items,
            "mastery": sum(item["mastery"] for item in items) / len(items) if items else 0}


def get_graph(tx, topic_id):
    if not db.rows(tx, db.graphs, db.graphs.c.topic_id == topic_id):
        return None
    return {
        "nodes": [node_view(node) for node in db.rows(tx, db.nodes, db.nodes.c.topic_id == topic_id)],
        "edges": db.rows(tx, db.edges, db.edges.c.topic_id == topic_id),
    }


def ensure_graph(tx, topic_id):
    db.get(tx, db.topics, topic_id)
    if not db.rows(tx, db.graphs, db.graphs.c.topic_id == topic_id):
        tx.execute(db.graphs.insert().values(topic_id=topic_id))


def save_node(tx, topic_id, values, node_id=None):
    items = values.get("items")
    if items is not None and len({item["id"] for item in items}) != len(items):
        raise HTTPException(422, "节点内的细项编号必须唯一")
    parent_id = values.get("parent_node_id")
    visited = {node_id} if node_id else set()
    while parent_id:
        if parent_id in visited:
            raise HTTPException(422, "父节点不能形成循环")
        visited.add(parent_id)
        parent_id = scoped(tx, db.nodes, topic_id, parent_id)["parent_node_id"]
    if node_id is None:
        ensure_graph(tx, topic_id)
        return node_view(db.add(tx, db.nodes, topic_id=topic_id,
                                **{"parent_node_id": None, "difficulty": None, **values}))
    scoped(tx, db.nodes, topic_id, node_id)
    return node_view(db.change(tx, db.nodes, node_id, **values))


def save_edge(tx, topic_id, source, target):
    scoped(tx, db.nodes, topic_id, source)
    scoped(tx, db.nodes, topic_id, target)
    if source == target:
        raise HTTPException(422, "请选择两个不同节点")
    existing = db.rows(tx, db.edges, db.edges.c.topic_id == topic_id,
                       db.edges.c.source_node_id == source, db.edges.c.target_node_id == target)
    return existing[0] if existing else db.add(
        tx, db.edges, topic_id=topic_id, source_node_id=source, target_node_id=target,
    )


def update_mastery(tx, topic_id, node_id, ratings):
    node = scoped(tx, db.nodes, topic_id, node_id)
    by_id = {rating["item_id"]: rating["mastery"] for rating in ratings}
    if not set(by_id) <= {item["id"] for item in node["items"]}:
        raise HTTPException(422, "细项不属于当前节点")
    items = [{**item, "mastery": by_id.get(item["id"], item.get("mastery", 0))}
             for item in node["items"]]
    updated = save_node(tx, topic_id, {"items": mastery_items(items)}, node_id)
    db.change(tx, db.topics, topic_id, last_studied_node_id=node_id)
    return updated


def remove_node(tx, topic_id, node_id, replacement=None):
    source = scoped(tx, db.nodes, topic_id, node_id)
    if replacement is not None:
        if node_id == replacement:
            raise HTTPException(422, "请选择其他节点作为合并目标")
        target = scoped(tx, db.nodes, topic_id, replacement)
        existing_ids = {item["id"] for item in target["items"]}
        transferred = [{**item, "id": db.new_id() if item["id"] in existing_ids else item["id"]}
                       for item in source["items"]]
        save_node(tx, topic_id, {"items": target["items"] + transferred}, replacement)
    children = db.rows(tx, db.nodes, db.nodes.c.parent_node_id == node_id)
    if replacement is not None:
        # A descendant can be the merge target. Detach it before moving children.
        ancestor = target["parent_node_id"]
        while ancestor and ancestor != node_id:
            ancestor = scoped(tx, db.nodes, topic_id, ancestor)["parent_node_id"]
        if ancestor == node_id:
            db.change(tx, db.nodes, replacement, parent_node_id=source["parent_node_id"])
    for child in children:
        if child["id"] != replacement:
            db.change(tx, db.nodes, child["id"], parent_node_id=replacement or source["parent_node_id"])
    affected = or_(db.edges.c.source_node_id == node_id, db.edges.c.target_node_id == node_id)
    old_edges = db.rows(tx, db.edges, affected)
    tx.execute(db.edges.delete().where(affected))
    if replacement is not None:
        for edge in old_edges:
            left = replacement if edge["source_node_id"] == node_id else edge["source_node_id"]
            right = replacement if edge["target_node_id"] == node_id else edge["target_node_id"]
            if left != right:
                save_edge(tx, topic_id, left, right)
    tx.execute(db.notes.update().where(db.notes.c.node_id == node_id).values(node_id=replacement))
    for route in db.rows(tx, db.routes, db.routes.c.topic_id == topic_id):
        updated = [replacement if value == node_id else value for value in route["node_ids"]]
        node_ids = list(dict.fromkeys(value for value in updated if value is not None))
        if node_ids != route["node_ids"]:
            db.change(tx, db.routes, route["id"], node_ids=node_ids)
    tx.execute(db.topics.update().where(db.topics.c.id == topic_id,
               db.topics.c.last_studied_node_id == node_id).values(last_studied_node_id=replacement))
    tx.execute(db.nodes.delete().where(db.nodes.c.id == node_id))


def save_route(tx, topic_id, values, route_id=None):
    for id in values.get("node_ids", []):
        scoped(tx, db.nodes, topic_id, id)
    if route_id is None:
        db.get(tx, db.topics, topic_id)
        return db.add(tx, db.routes, topic_id=topic_id, **values)
    scoped(tx, db.routes, topic_id, route_id)
    return db.change(tx, db.routes, route_id, **values)


@router.get("/graph")
def graph(request: Request, topic_id: str):
    with request.app.state.store.transaction() as tx:
        db.get(tx, db.topics, topic_id)
        return get_graph(tx, topic_id)


@router.post("/graph/nodes")
def create_node(request: Request, topic_id: str, body: c.Node):
    with request.app.state.store.transaction() as tx:
        return save_node(tx, topic_id, body.model_dump())


@router.patch("/graph/nodes/{node_id}")
def edit_node(request: Request, topic_id: str, node_id: str, body: c.NodePatch):
    with request.app.state.store.transaction() as tx:
        values = body.model_dump(exclude_unset=True)
        values = {key: value for key, value in values.items()
                  if value is not None or key in {"parent_node_id", "difficulty"}}
        return save_node(tx, topic_id, values, node_id)


@router.delete("/graph/nodes/{node_id}", status_code=204)
def delete_node(request: Request, topic_id: str, node_id: str):
    with request.app.state.store.transaction() as tx:
        remove_node(tx, topic_id, node_id)
    return Response(status_code=204)


@router.post("/graph/nodes/{node_id}/merge")
def merge_node(request: Request, topic_id: str, node_id: str, body: c.Merge):
    with request.app.state.store.transaction() as tx:
        remove_node(tx, topic_id, node_id, body.target_node_id)
        return get_graph(tx, topic_id)


@router.post("/graph/edges")
def create_edge(request: Request, topic_id: str, body: c.Edge):
    with request.app.state.store.transaction() as tx:
        return save_edge(tx, topic_id, body.source_node_id, body.target_node_id)


@router.delete("/graph/edges/{edge_id}", status_code=204)
def delete_edge(request: Request, topic_id: str, edge_id: str):
    with request.app.state.store.transaction() as tx:
        scoped(tx, db.edges, topic_id, edge_id)
        tx.execute(db.edges.delete().where(db.edges.c.id == edge_id))
    return Response(status_code=204)


@router.get("/routes")
def routes(request: Request, topic_id: str):
    with request.app.state.store.transaction() as tx:
        return db.rows(tx, db.routes, db.routes.c.topic_id == topic_id)


@router.post("/routes")
def create_route(request: Request, topic_id: str, body: c.Route):
    with request.app.state.store.transaction() as tx:
        return save_route(tx, topic_id, body.model_dump())


@router.patch("/routes/{route_id}")
def edit_route(request: Request, topic_id: str, route_id: str, body: c.RoutePatch):
    with request.app.state.store.transaction() as tx:
        return save_route(tx, topic_id, body.model_dump(exclude_none=True), route_id)


@router.delete("/routes/{route_id}", status_code=204)
def delete_route(request: Request, topic_id: str, route_id: str):
    with request.app.state.store.transaction() as tx:
        scoped(tx, db.routes, topic_id, route_id)
        tx.execute(db.topics.update().where(db.topics.c.id == topic_id,
                   db.topics.c.active_route_id == route_id).values(active_route_id=None))
        tx.execute(db.routes.delete().where(db.routes.c.id == route_id))
    return Response(status_code=204)
