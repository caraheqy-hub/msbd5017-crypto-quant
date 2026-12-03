"""Build the pinned public source plus our sample algorithm in the build folder."""
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
LEAN = ROOT / 'build/quantconnect-src'
REVISION = 'c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb'


def main():
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=LEAN, capture_output=True, text=True, check=True).stdout.strip()
    if revision != REVISION:
        raise ValueError('Use the source revision stated in the study README')
    shutil.copyfile(Path(__file__).with_name('Group27CryptoResearchAlgorithm.cs'),
                    LEAN / 'Algorithm.CSharp/Group27CryptoResearchAlgorithm.cs')
    env = {k: v for k, v in os.environ.items() if k.lower() not in ('http_proxy', 'https_proxy', 'all_proxy')}
    env.update({'DOTNET_CLI_HOME': str(ROOT / 'build/dotnet-home'), 'NUGET_PACKAGES': str(ROOT / 'build/nuget-cache'),
                'DOTNET_CLI_TELEMETRY_OPTOUT': '1'})
    with (ROOT / 'build/quantconnect-algorithm-build.log').open('w', encoding='utf-8') as f:
        result = subprocess.run(['dotnet', 'build', 'Launcher/QuantConnect.Lean.Launcher.csproj', '-c', 'Release',
                                 '-m:1', '-nodeReuse:false', '-v', 'minimal', '-p:RunAnalyzersDuringBuild=false'],
                                cwd=LEAN, env=env, stdout=f, stderr=subprocess.STDOUT)
    print('Build exit:', result.returncode)
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
