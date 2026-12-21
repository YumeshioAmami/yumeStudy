"""Regression checks for the 408 models added after the coverage audit."""
import json
from dataclasses import asdict
from random import Random

from backend.contracts import ToolResult
from backend.pack_catalog import PACKS
from backend.study_408_figures import EXAM_408_MIME

TOOLS = PACKS["postgraduate_408"]["tools"]


def check(group, model, **parameters):
    _, schema, _, execute = TOOLS["exam_408_" + group]
    inputs = json.dumps({"scenario": {"model": model, **parameters}})
    result = execute(schema.model_validate_json(inputs))
    assert isinstance(result, ToolResult) and result.artifact.mime_type == EXAM_408_MIME
    assert result.artifact.data.keys() & {"frames", "table", "timeline"}
    json.dumps(asdict(result), allow_nan=False)
    return result.summary


def verify_tree(diagram, expected, kind, order):
    nodes = {node["id"]: node for node in diagram["nodes"]}
    if not expected:
        assert not nodes and not diagram["edges"]
        return
    children = {identifier: [] for identifier in nodes}
    for edge in diagram["edges"]:
        children[edge["from"]].append((edge["to"], edge["label"]))
    leaf_depths = set()
    leaves = []
    seen = set()

    def walk(identifier):
        node = nodes[identifier]
        assert identifier not in seen
        seen.add(identifier)
        keys = [int(value) for value in node["label"].split(" | ")]
        assert keys == sorted(set(keys))
        children_here = children[identifier]
        if kind == "avl":
            assert len(keys) == 1 and len(children_here) <= 2
            left, right = children_here if len(children_here) == 2 else (
                (children_here[0], None) if children_here and children_here[0][1] == "左"
                else (None, children_here[0] if children_here else None)
            )
            lower, left_depth = walk(left[0]) if left else ([], 0)
            upper, right_depth = walk(right[0]) if right else ([], 0)
            assert abs(left_depth - right_depth) <= 1
            values = lower + keys + upper
            assert values == sorted(set(values))
            return values, 1 + max(left_depth, right_depth)

        if identifier != "root":
            minimum = order//2 if kind == "bplus" and not children_here else (order-1)//2
            assert len(keys) >= minimum, (kind, order, diagram)
        assert 1 <= len(keys) < order
        if not children_here:
            leaf_depths.add(node["depth"])
            leaves.append(identifier)
            return keys
        assert len(children_here) == len(keys) + 1
        groups = [walk(child) for child, _ in children_here]
        if kind == "bplus":
            assert keys == [group[0] for group in groups[1:]]
            values = [value for group in groups for value in group]
        else:
            values = [value for key, group in zip(keys, groups) for value in [*group, key]] + groups[-1]
        assert values == sorted(set(values))
        return values

    actual = walk("root")
    if kind == "avl":
        actual = actual[0]
    else:
        assert len(leaf_depths) == 1
    assert actual == sorted(expected) and len(seen) == len(nodes)
    if kind == "bplus":
        assert diagram["leaf_order"] == leaves


def test_trees():
    cases = 0
    for kind, order in [("avl",None), *[(kind,m) for kind in ("btree","bplus") for m in range(3,11)]]:
        for seed in range(12):
            rng = Random(seed)
            keys = rng.sample(range(-100,101),24)
            operations = [{"action":"insert","key":key} for key in keys]
            rng.shuffle(keys)
            operations.extend({"action":"delete","key":key} for key in keys)
            operations.extend([{"action":"delete","key":999},{"action":"insert","key":0}])
            parameters = {"order":order} if order is not None else {}
            result = check("structures","balanced_tree",kind=kind,operations=operations,**parameters)
            expected = set()
            for action, step in zip(operations,result["steps"],strict=True):
                (expected.add if action["action"]=="insert" else expected.discard)(action["key"])
                verify_tree(step["diagram"],expected,kind,order)
            cases += len(operations)
    return cases


def test_representative_exercises():
    checks = [
        ("structures","linked_list",dict(operation="reverse",values=[2,2,3]),"nodes",["A3","A2","A1"]),
        ("structures","linked_list",dict(operation="delete",values=[2,2,3,2],key=2),"values",[3]),
        ("structures","linked_list",dict(operation="merge",values=[1,2,2],second=[2,4]),"nodes",["A1","A2","A3","B1","B2"]),
        ("structures","linked_list",dict(operation="reverse",values=[]),"values",[]),
        ("structures","external_merge",dict(runs=[8,10,4,7],fan_in=3,buffers=4),"total_io",102),
        ("structures","external_merge",dict(runs=[8,10,4,7],fan_in=3,carry_single=False),"total_io",116),
        ("structures","external_merge",dict(runs=[8],fan_in=2),"passes",0),
        ("architecture","datapath",dict(instruction="store",mode="base_offset",operand=8,address_register=256,
                                        source_value=99),"write_address",264),
        ("architecture","datapath",dict(instruction="store",mode="base_offset",operand=8,address_register=256,
                                        source_value=99),"write_value",99),
        ("architecture","datapath",dict(instruction="load",mode="memory_indirect",operand=10,memory={10:25,25:9}),
         "data_reads",[10,25]),
        ("architecture","datapath",dict(instruction="branch",mode="pc_relative",pc=100,operand=-8),"pc_next",96),
        ("architecture","pipeline_hazards",dict(instructions=[{"kind":"load","writes":"R1"},{"kind":"alu","reads":["R1"]}]),
         "cycles",7),
        ("architecture","pipeline_hazards",dict(forwarding=False,instructions=[
         {"kind":"load","writes":"R1"},{"kind":"alu","reads":["R1"]}]),"cycles",8),
        ("architecture","pipeline_hazards",dict(branch_penalty=0,instructions=[{"kind":"branch","taken":True},{"kind":"nop"}]),
         "cycles",6),
        ("architecture","pipeline_hazards",dict(branch_penalty=2,instructions=[{"kind":"branch","taken":True},{"kind":"nop"}]),
         "cycles",8),
        ("architecture","pipeline_hazards",dict(split_memory=False,instructions=[
         {"kind":"load","writes":"R1"},{"kind":"nop"},{"kind":"nop"},{"kind":"nop"}]),"cycles",9),
        ("architecture","dma",dict(bytes_total=33,bus_bits=32,frequency_hz=100_000_000,burst_words=4,arbitration_cycles=2),
         "bus_cycles",15),
        ("architecture","dma",dict(bytes_total=1,bus_bits=64,frequency_hz=10,cpu_shares_bus=False),"cpu_wait_bus_cycles",0),
        ("systems","semaphores",dict(initial={"empty":0,"mutex":1},programs={
         "P":[{"action":"P","semaphore":"mutex"},{"action":"P","semaphore":"empty"}],
         "C":[{"action":"P","semaphore":"mutex"},{"action":"V","semaphore":"empty"}]},schedule=["P","P","C"]),
         "deadlocked",True),
        ("systems","semaphores",dict(initial={"s":0},programs={
         "A":[{"action":"P","semaphore":"s"}],"B":[{"action":"P","semaphore":"s"}],
         "C":[{"action":"V","semaphore":"s"}]},schedule=["A","B","C"]),"blocked",{"B":"s"}),
        ("systems","tlb_walk",dict(level_bits=[2,2],offset_bits=4,addresses=[0x5F,0x50,0x60,0x70,0x100],
         mapping={5:9,6:None},tlb_entries=2,memory_ns=10,tlb_ns=1),"hits",1),
        ("network","switch_learning",dict(ports=[1,2,3],frames=[
         {"ingress":1,"source":"a","destination":"b"},{"ingress":2,"source":"b","destination":"a"},
         {"ingress":3,"source":"a","destination":"b"}]),"table",{"a":3,"b":2}),
        ("network","arq",dict(protocol="go_back_n",sequence_bits=3,window=4,lost_index=1,start=6),
         "retransmissions",[7,8,9]),
        ("network","arq",dict(protocol="selective_repeat",sequence_bits=3,window=4,lost_index=1,start=6),
         "retransmissions",[7]),
        ("network","congestion",dict(variant="reno",initial_cwnd=8,initial_ssthresh=8,
         events=["triple_ack","recovery_ack","ack_round","timeout"]),"cwnd",1),
        ("network","congestion",dict(variant="tahoe",initial_cwnd=9,initial_ssthresh=8,
         events=["triple_ack"]),"cwnd",1),
        ("network","web_timing",dict(dns_rtts=[10,20],http_rtt=40,mode="nonpersistent_parallel",
         objects=[0,0,0,0,0],connections=2),"total",350),
        ("network","web_timing",dict(dns_rtts=[10,20],http_rtt=40,mode="persistent_pipeline",
         objects=[0,0,0,0,0]),"total",150),
    ]
    for group,model,parameters,key,expected in checks:
        obtained = check(group,model,**parameters)[key]
        assert obtained==expected, (model,key,obtained,expected)
    return len(checks)


if __name__ == "__main__":
    print(f"PASS: {test_representative_exercises()} exercise assertions and {test_trees()} AVL/B/B+ operations")
