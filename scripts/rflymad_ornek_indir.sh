#!/usr/bin/env bash
# RflyMAD örnek verisini (SampleData: SIL, HIL, Real; 36 vaka, ~357 MB) Beihang Üniversitesi
# paylaşım sunucusundan indirip data/raw/rflymad/SampleData/ altına açar.
# Paylaşım sayfası: https://bhpan.buaa.edu.cn/link/AA2F44EA2844824716A87512E959952823
set -euo pipefail
cd "$(dirname "$0")/.."
H=https://bhpan.buaa.edu.cn; L=AA2F44EA2844824716A87512E959952823
B="gns://0A3E04B8A80A406A8CA4A15B914AE51D/8734B48C91BE48519A998E1BBA3BA9B6/6A5F38DA63C741F9A3318EEA832B3062"
mkdir -p data/raw/rflymad/SampleData
# 1) paylaşım bağlantısından geçici erişim anahtarı al
TOK=$(curl -s -I "$H/link/$L" | grep -i "link_token" | sed -E 's/.*link_token:[A-Z0-9]+=([^;]+);.*/\1/' | tr -d '\r')
# 2) her zip için imzalı indirme adresi iste ve indir
for p in "SIL:836252F0D2B94455AC1EE637B1576008" "HIL:A3C5C97436A74F458CDC832C0DC0A0BF" "Real:91CA692D8DA84882957F778240B8120C"; do
  n=${p%%:*}; id=${p##*:}
  url=$(curl -s -X POST "$H/api/efast/v1/file/osdownload" -H "Authorization: Bearer $TOK" \
        -H "Content-Type: application/json" -d "{\"docid\":\"$B/$id\",\"authtype\":\"QUERY_STRING\"}" \
        | python -c "import sys,json; print(json.load(sys.stdin)['authrequest'][1])")
  curl -s -o "data/raw/rflymad/SampleData_$n.zip" "$url"
  unzip -q -o "data/raw/rflymad/SampleData_$n.zip" -d data/raw/rflymad/SampleData
  echo "$n indirildi"
done
