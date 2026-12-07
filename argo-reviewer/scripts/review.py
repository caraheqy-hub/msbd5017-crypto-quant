"""Small offline distribution entry point; delegates all audit calculations unchanged."""
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
SKILL_ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('argo_saved_inspector',
    SKILL_ROOT/'scripts'/'_vendor'/'audit_tool.py')
inspector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inspector)


def main(argv=None):
    result = dict(schema='argo.distributed-review.v1', operation=None,
                  execution_status='error', network_requests=0, transactions_sent=0)
    try:
        parser = inspector.JSONArgumentParser(description=__doc__)
        sub = parser.add_subparsers(dest='operation', required=True)
        view = sub.add_parser('inspect', help='Read a saved full receiver-audit JSON')
        view.add_argument('--report', required=True)
        view.add_argument('--expected-sha256')
        check = sub.add_parser('check', help='Verify an extracted delivery directory; requires main project')
        check.add_argument('--directory', required=True)
        check.add_argument('--project-root', help='Operator-selected trusted main project checkout')
        check.add_argument('--expected-sha256')
        args = parser.parse_args(argv)
        result['operation'] = args.operation
        if args.operation == 'inspect':
            data = inspector.inspect_report(args.report, args.expected_sha256)
            code = 1 if data['inspection_status'] == 'inconsistent' else 0
        else:
            root = Path(args.project_root).absolute() if args.project_root else SKILL_ROOT.parent
            module_dir = root/'final_project'
            if not (module_dir/'run_delivery.py').is_file():
                raise inspector.ToolError('MAIN_PROJECT_REQUIRED')
            # Operator-trusted code, never a path read from received evidence.
            sys.path.insert(0, str(module_dir))
            import run_delivery
            verified = run_delivery.verify(Path(args.directory), args.expected_sha256)
            data = dict(result=verified,
                        scope='Current local file integrity and internal bindings only; no replay, network or origin authentication.')
            code = 0 if verified['status'] == 'pass' else 1
        result.update(execution_status='completed', data=data)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, ImportError) as error:
        result['error'] = dict(code=str(error) if isinstance(error, inspector.ToolError) else type(error).__name__,
                              message='Verification not established. Check input format, local dependencies and permissions.')
        code = 2
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
