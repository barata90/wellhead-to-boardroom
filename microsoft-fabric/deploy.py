"""Publishes everything to one Fabric workspace with Microsoft's fabric-cicd library.

    python microsoft-fabric/deploy.py --environment test --workspace-id <guid>

The order matters: storage first, then the semantic model and reports, the pipeline last, because the pipeline points
at all of them. Items that are no longer in Git are removed, except the ones that hold data.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from fabric_cicd import FabricWorkspace, append_feature_flag, publish_all_items, unpublish_all_orphan_items

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("microsoft-fabric/workspace", ["Lakehouse", "Warehouse", "MirroredDatabase", "Environment", "VariableLibrary", "Notebook", "Dataflow"]),
    ("power-bi", ["SemanticModel", "Report", "PaginatedReport"]),
    ("microsoft-fabric/workspace", ["DataPipeline"]),
]
CODE_ONLY = ["VariableLibrary", "Notebook", "Dataflow", "DataPipeline", "SemanticModel", "Report", "PaginatedReport"]


def deploy(environment: str, workspace_id: str, credential) -> None:
    append_feature_flag("enable_shortcut_publish")
    for folder, types in STEPS:
        target = FabricWorkspace(workspace_id=workspace_id, environment=environment, repository_directory=str(ROOT / folder),
                                 item_type_in_scope=types, token_credential=credential)
        publish_all_items(target)
        removable = [t for t in types if t in CODE_ONLY]
        if removable and len(removable) == len(types):
            unpublish_all_orphan_items(target)


if __name__ == "__main__":
    from azure.identity import AzureCliCredential

    p = argparse.ArgumentParser()
    p.add_argument("--environment", required=True, choices=["test", "prod"])
    p.add_argument("--workspace-id", required=True)
    a = p.parse_args()
    deploy(a.environment, a.workspace_id, AzureCliCredential())
