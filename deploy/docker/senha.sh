#!/bin/sh
# Liga a senha do nginx se USUARIO e SENHA estiverem definidos. Uma só das duas é um erro:
# o sistema não pode ficar aberto por engano.
set -eu

acesso=/etc/nginx/acesso.conf
senhas=/etc/nginx/senhas

if [ -z "${USUARIO:-}" ] && [ -z "${SENHA:-}" ]; then
    : > "$acesso"
    echo "Lottery Analyzer: sem senha. Qualquer pessoa da rede pode ver e alterar os dados."
    exit 0
fi
if [ -z "${USUARIO:-}" ] || [ -z "${SENHA:-}" ]; then
    echo "Lottery Analyzer: defina USUARIO e SENHA juntos." >&2
    exit 1
fi
case "$USUARIO" in
    *:*)
        echo "Lottery Analyzer: USUARIO não pode ter dois-pontos." >&2
        exit 1
        ;;
esac

resumo=$(printf '%s\n' "$SENHA" | mkpasswd -m sha512 -P 0)
printf '%s:%s\n' "$USUARIO" "$resumo" > "$senhas"
chown root:nginx "$senhas"
chmod 640 "$senhas"
cat > "$acesso" <<FIM
auth_basic "Lottery Analyzer";
auth_basic_user_file $senhas;
FIM
echo "Lottery Analyzer: acesso com senha."
