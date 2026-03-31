import ast
src = open("src/dqops_py/models/persist.py", encoding="utf-8").read()
tree = ast.parse(src)
targets = {"TableComparison","TableComparisonResult","ErrorSample","CheckResultRow","ResultRun","ScheduleDB","ColumnStatistics"}
for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef) and node.name in targets:
        fields = []
        for item in node.body:
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                fields.append(item.target.id)
        print(f"{node.name}: {fields}")

