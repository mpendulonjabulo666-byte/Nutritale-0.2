#!/usr/bin/env bash
# scripts/security-check.sh
#
# One command for the owner's terminal. It runs the CLAUDE.md pre-push checks 1 and 2 and the
# V1 security checks from docs/SECURITY_PLAN_V1.md (sections 3 and 10). It only reads: it changes
# no file, pushes nothing and sends nothing. `npm audit` is the only step that needs the network.
#
#   bash scripts/security-check.sh          everything
#   bash scripts/security-check.sh --fast   skip the test run (typecheck and scans only)
#
# Lines start with a status word: DONE, FAILED, UNABLE, CONFIRM?, WAITING, UNKNOWN.
# Exit code 1 if any line is FAILED, otherwise 0. It never prints a secret value: for a hit in the
# secret scan it prints file:line only. A pattern scan is not proof (CLAUDE.md step 2, plan G3).
set -u

FAST=0
[ "${1:-}" = "--fast" ] && FAST=1

cd "$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "FAILED    not inside a git repository"; exit 2; }

FAILED=0; UNABLE=0; CONFIRM=0
say() {
  printf '%-9s %s\n' "$1" "$2"
  case "$1" in
    FAILED) FAILED=$((FAILED + 1)) ;;
    UNABLE) UNABLE=$((UNABLE + 1)) ;;
    'CONFIRM?') CONFIRM=$((CONFIRM + 1)) ;;
  esac
}
tail10() { tail -n 10 | sed 's/^/            | /'; }

echo "NutriTale security check on branch: $(git rev-parse --abbrev-ref HEAD) ($(git rev-parse --short HEAD))"
echo

# 1. Hidden characters (CLAUDE.md pre-push step 1) ------------------------------------------
HIDDEN_CLASS='\x{200B}-\x{200F}\x{202A}-\x{202E}\x{2060}-\x{2064}\x{FEFF}'
if [ -z "${SEC_FORCE_PERL:-}" ] && echo x | LC_ALL=C.UTF-8 grep -P x >/dev/null 2>&1; then
  how="grep -P"
  hits=$(LC_ALL=C.UTF-8 grep -rnP "[$HIDDEN_CLASS]" --exclude-dir=.git --exclude-dir=node_modules . 2>/dev/null | cut -d: -f1,2)
elif command -v perl >/dev/null 2>&1; then
  # macOS grep has no -P, so use perl for the same character list.
  how="perl (this grep has no -P)"
  hits=$(find . \( -name .git -o -name node_modules \) -prune -o -type f -print0 \
    | xargs -0 perl -CSD -ne "print \"\$ARGV:\$.\n\" if /[$HIDDEN_CLASS]/; close ARGV if eof" 2>/dev/null)
else
  how=""
  hits=""
fi
if [ -z "$how" ]; then
  say UNABLE "hidden characters: neither grep -P nor perl is available"
elif [ -n "$hits" ]; then
  say FAILED "hidden characters found (zero-width or direction-control), by $how:"
  echo "$hits" | head -20 | sed 's/^/            | /'
else
  say DONE "hidden characters: none found (by $how)"
fi

# 2. Secrets (CLAUDE.md pre-push step 2) -----------------------------------------------------
envs=$(git ls-files | grep -E '(^|/)\.env($|\.)' | grep -vE '\.env\.example$')
if [ -n "$envs" ]; then
  say FAILED ".env file is tracked by git:"
  echo "$envs" | sed 's/^/            | /'
else
  say DONE "no .env file is tracked (only .env.example allowed)"
fi

SECRET_RE='-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36,}|xox[baprs]-[A-Za-z0-9-]{10,}'
URI_RE='mongodb(\+srv)?://[^:/@[:space:]]+:[^@[:space:]]+@'
JWT_RE='eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}'
tracked() { git ls-files -z | grep -zvE '(^|/)package-lock\.json$'; }
hits=$(tracked | xargs -0 grep -InE -e "$SECRET_RE" 2>/dev/null | cut -d: -f1,2)
# -o prints only the matched "scheme://user:password@" part, so the placeholder filter looks at the
# credentials and not at the rest of the line (a host name must not excuse a real password).
uri_hits=$(tracked | xargs -0 grep -InoE "$URI_RE" 2>/dev/null \
  | grep -viE '://[^@]*(<[^>]*>|password|changeme|example|placeholder|your[-_]|xxx|\*\*\*)' | cut -d: -f1,2)
# A JWT-shaped string is only a secret if its signature is real. A real HS256 signature is random
# bytes (never all printable text); a hand-written test fixture has a plain-text signature.
jwt_plain_text_signature() {
  node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const g=(s.trim().split(".")[2]||"").replace(/-/g,"+").replace(/_/g,"/");const b=Buffer.from(g,"base64");process.exit(b.length>0&&[...b].every(c=>c>=32&&c<=126)?0:1)})'
}
jwt_fixtures=0; jwt_real=""
jwt_rows=$(tracked | xargs -0 grep -InoE "$JWT_RE" 2>/dev/null)
while IFS= read -r row; do
  [ -z "$row" ] && continue
  loc=$(printf '%s' "$row" | cut -d: -f1,2); tok=$(printf '%s' "$row" | cut -d: -f3-)
  if printf '%s\n' "$tok" | jwt_plain_text_signature; then
    jwt_fixtures=$((jwt_fixtures + 1))
  else
    jwt_real="$jwt_real$loc"$'\n'
  fi
done <<EOF
$jwt_rows
EOF
if [ -n "$hits$uri_hits$jwt_real" ]; then
  say FAILED "secret-looking text in tracked files (file:line only, value not shown):"
  printf '%s\n%s\n%s\n' "$hits" "$uri_hits" "$jwt_real" | sed '/^$/d' | head -20 | sed 's/^/            | /'
elif [ "$jwt_fixtures" -gt 0 ]; then
  say DONE "secret pattern scan of tracked files: none found ($jwt_fixtures JWT-shaped test fixtures have plain-text signatures, so they are fake)"
else
  say DONE "secret pattern scan of tracked files: no key, token or password-bearing connection string"
fi

# 3. Typecheck, lint, tests ------------------------------------------------------------------
if [ ! -d node_modules ]; then
  say UNABLE "typecheck and tests: node_modules is missing, run npm install first"
else
  out=$(npm run typecheck 2>&1); rc=$?
  if [ $rc -eq 0 ]; then say DONE "typecheck (npm run typecheck)"; else say FAILED "typecheck:"; echo "$out" | tail10; fi

  out=$(npm run lint 2>&1); rc=$?
  if [ $rc -ne 0 ]; then say FAILED "lint:"; echo "$out" | tail10
  elif echo "$out" | grep -qi 'stub'; then say UNABLE "lint: at least one workspace only has a stub (no real lint yet)"
  else say DONE "lint"; fi

  if [ $FAST -eq 1 ]; then
    say WAITING "tests skipped (--fast)"
  else
    out=$(npm test 2>&1); rc=$?
    counts=$(echo "$out" | grep -E 'Tests +[0-9]+' | sed 's/^ *//' | tr '\n' ';')
    if [ $rc -eq 0 ]; then say DONE "tests (npm test): ${counts:-passed}"; else say FAILED "tests: ${counts}"; echo "$out" | tail10; fi
  fi
fi

# 4. Dependencies ----------------------------------------------------------------------------
count_vulns() {
  node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{try{const j=JSON.parse(s);console.log(j.metadata.vulnerabilities.total)}catch(e){console.log("ERR")}})'
}
if [ -d apps/api ]; then
  n=$(npm audit --omit=dev --workspace apps/api --json 2>/dev/null | count_vulns)
  case "$n" in
    0) say DONE "npm audit, API production dependencies: 0 vulnerabilities" ;;
    ERR|'') say UNABLE "npm audit for the API: no answer (offline?)" ;;
    *) say FAILED "npm audit, API production dependencies: $n vulnerabilities (run: npm audit --omit=dev --workspace apps/api)" ;;
  esac
else
  say UNKNOWN "npm audit for the API: apps/api is not on this branch"
fi
n=$(npm audit --json 2>/dev/null | count_vulns)
case "$n" in
  0) say DONE "npm audit, whole repo: 0 vulnerabilities" ;;
  ERR|'') say UNABLE "npm audit for the whole repo: no answer (offline?)" ;;
  *) say 'CONFIRM?' "npm audit, whole repo: $n vulnerabilities, build tooling (plan G12: try npm audit fix on a branch, test the phone build)" ;;
esac

# 5. Public-key crypto inventory (plan section 10.4, item 1) ---------------------------------
dirs=""
for d in apps packages; do [ -d "$d" ] && dirs="$dirs $d"; done
if [ -n "$dirs" ]; then
  hits=$(grep -rnE "RS256|ES256|PS256|EdDSA|generateKeyPair|createSign|createVerify|importSPKI|importPKCS8|createECDH|subtle\.(sign|verify|generateKey)" \
    $dirs --include=*.ts --include=*.tsx --exclude-dir=node_modules 2>/dev/null | cut -d: -f1,2)
  if [ -z "$hits" ]; then
    say DONE "public-key crypto inventory: no RSA, ECDSA, EdDSA, key-pair or signing code in apps or packages"
  else
    say 'CONFIRM?' "public-key crypto found; plan 10.4 item 6 says no new one without the owner's yes:"
    echo "$hits" | head -20 | sed 's/^/            | /'
  fi
fi

# 6. Node and post-quantum key exchange (plan section 10.3) ----------------------------------
if command -v node >/dev/null 2>&1; then
  major=$(node -p 'process.versions.node.split(".")[0]')
  ossl=$(node -p 'process.versions.openssl')
  if [ "$major" -ge 22 ]; then say DONE "Node $(node -v), OpenSSL $ossl (Node 22 or newer)"; else say FAILED "Node $(node -v): plan 10.4 needs Node 22 or newer"; fi
  if node -e 'require("tls").createSecureContext({ecdhCurve:"X25519MLKEM768"})' 2>/dev/null; then
    if node -e 'require("tls").createSecureContext({ecdhCurve:"NOTAGROUP"})' 2>/dev/null; then
      say UNKNOWN "post-quantum key exchange: Node accepts any group name, so this check proves nothing"
    else
      say DONE "post-quantum key exchange: this Node accepts X25519MLKEM768 and rejects a made-up group name"
    fi
  else
    say FAILED "post-quantum key exchange: this Node does not accept X25519MLKEM768"
  fi
else
  say UNABLE "Node is not installed"
fi

# 7. What a script cannot do -----------------------------------------------------------------
echo
say WAITING "CLAUDE.md step 3: add files by name (git add <file>), never git add -A or git add ."
say WAITING "CLAUDE.md step 4: read git diff --staged, every line, before each commit"
say WAITING "host checks (certificate chain, HSTS, key exchange) need a deployed host: plan sections 9 and 10"
echo
echo "Summary: FAILED $FAILED, UNABLE $UNABLE, CONFIRM? $CONFIRM"
[ $FAILED -eq 0 ] || exit 1
exit 0
