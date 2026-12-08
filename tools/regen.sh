#!/bin/sh
# Regenera bot/cavb/gen/*.py a partir del codigo MQL5 original de CAVB.
# Uso: tools/regen.sh [carpeta_Include] [archivo_EA.mq5]   (por defecto mql5/Include y mql5/CAVB_v3.mq5)
set -e
cd "$(dirname "$0")/.."
I="${1:-mql5/Include}"; EA="${2:-mql5/CAVB_v3.mq5}"
python3 tools/gen_defaults.py "$I/Config.mqh" bot/cavb/defaults.py
python3 - "$EA" <<'P'
import re,sys
src=open(sys.argv[1],encoding='utf-8',errors='ignore').read()
src=re.sub(r'#property[^\n]*\n','',src); src=re.sub(r'#include[^\n]*\n','',src)
open('/tmp/ea.mqh','w').write('class CAVBExpert\n{\n'+src+'\n};\n')
P
MODS="RegimeEngine SignalEngine TradeHorizonEngine TradeThesisEngine EntryValidator RiskEngine PortfolioRisk RiskGuardian CompressionBreakoutEngine CompressionRetestEngine MeanReversionEngine TrendPullbackExpansionEngine LiquiditySweepReclaimEngine STMACDConfirmationEngine ShadowOpportunity PositionManager ExecutionEngine PaperExecution MarketData Indicators"
ALL=""; for f in $MODS; do ALL="$ALL,$I/$f.mqh"; done; ALL="${ALL#,},/tmp/ea.mqh"
mkdir -p bot/cavb/gen
for f in $MODS; do
  out=bot/cavb/gen/$(echo $f | sed 's/\([a-z]\)\([A-Z]\)/\1_\2/g' | tr A-Z a-z).py
  python3 tools/mql2py.py "$I/$f.mqh" "$out" --refs "$ALL"
done
python3 tools/mql2py.py /tmp/ea.mqh bot/cavb/gen/expert.py --refs "$ALL"
