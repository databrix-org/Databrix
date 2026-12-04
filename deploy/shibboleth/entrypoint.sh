#!/bin/sh
# Renders the SP configuration from the environment, creates the SP key pair once (volume), starts shibd + Apache.
set -eu
: "${SSO_GATEWAY_SECRET:?set SSO_GATEWAY_SECRET (shared with Databrix)}"
: "${SP_PUBLIC_ORIGIN:?e.g. http://localhost:8080}" "${IDP_ENTITY_ID:?}"
[ -n "${IDP_METADATA_URL:-}${IDP_METADATA_FILE:-}" ] || { echo "Set IDP_METADATA_URL or IDP_METADATA_FILE" >&2; exit 1; }
export SP_ENTITY_ID="${SP_ENTITY_ID:-$SP_PUBLIC_ORIGIN/shibboleth}"
case "$SP_PUBLIC_ORIGIN" in https://*) export SP_HANDLER_SSL=true SP_COOKIE_PROPS=https ;;
  *) export SP_HANDLER_SSL=false SP_COOKIE_PROPS=http ;; esac
keys=/etc/shibboleth/keys
if [ ! -f "$keys/sp-key.pem" ]; then
  sp_host="${SP_ENTITY_ID#*://}"; sp_host="${sp_host%%/*}"; sp_host="${sp_host%%:*}"  # CN: bare host name
  openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -subj "/CN=$sp_host" \
    -keyout "$keys/sp-key.pem" -out "$keys/sp-cert.pem" 2>&1 | grep -v '^[.+*-]*$' >&2 || true
  [ -s "$keys/sp-cert.pem" ] || { echo "Could not create the SP key pair in $keys" >&2; exit 1; }
  chown _shibd:_shibd "$keys"/sp-*.pem && chmod 600 "$keys/sp-key.pem"
fi
# IdP metadata trust. Federation (DFN-AAI): remote aggregate + its signing certificate (signature and validUntil
# are enforced). Direct DHBW exchange: a metadata file the operator placed in /etc/shibboleth/trust.
# Unsigned remote metadata is accepted only for the local test IdP (http origin).
trust=/etc/shibboleth/trust
if [ -n "${IDP_METADATA_FILE:-}" ]; then
  [ -f "$trust/$IDP_METADATA_FILE" ] || { echo "IdP metadata file $trust/$IDP_METADATA_FILE missing" >&2; exit 1; }
  METADATA_PROVIDER="<MetadataProvider type=\"XML\" validate=\"true\" path=\"$trust/$IDP_METADATA_FILE\"/>"
elif [ -n "${IDP_METADATA_SIGNING_CERT:-}" ]; then
  [ -f "$trust/$IDP_METADATA_SIGNING_CERT" ] || { echo "Signing certificate $trust/$IDP_METADATA_SIGNING_CERT missing" >&2; exit 1; }
  METADATA_PROVIDER="<MetadataProvider type=\"XML\" validate=\"true\" url=\"$IDP_METADATA_URL\"
        backingFilePath=\"idp-metadata.xml\" maxRefreshDelay=\"3600\">
      <MetadataFilter type=\"RequireValidUntil\" maxValidityInterval=\"2419200\"/>
      <MetadataFilter type=\"Signature\" certificate=\"$trust/$IDP_METADATA_SIGNING_CERT\" verifyBackup=\"false\"/>
      <MetadataFilter type=\"EntityRole\"><RetainedRole>md:IDPSSODescriptor</RetainedRole></MetadataFilter>
    </MetadataProvider>"
else
  case "$SP_PUBLIC_ORIGIN" in https://*)
    echo "Production SP needs IDP_METADATA_SIGNING_CERT (federation) or IDP_METADATA_FILE (direct exchange)" >&2
    exit 1 ;;
  esac
  METADATA_PROVIDER="<MetadataProvider type=\"XML\" validate=\"true\" url=\"$IDP_METADATA_URL\"
        backingFilePath=\"idp-metadata.xml\" maxRefreshDelay=\"3600\"/>"
fi
export METADATA_PROVIDER SP_SUPPORT_CONTACT="${SP_SUPPORT_CONTACT:-root@localhost}"
envsubst '$SP_ENTITY_ID $SP_HANDLER_SSL $SP_COOKIE_PROPS $IDP_ENTITY_ID $METADATA_PROVIDER $SP_SUPPORT_CONTACT' \
  < /etc/shibboleth/shibboleth2.xml.template > /etc/shibboleth/shibboleth2.xml
export DATABRIX_BACKEND="${DATABRIX_BACKEND:-http://backend:8000}" SSO_SUBJECT_ATTRIBUTE="${SSO_SUBJECT_ATTRIBUTE:-subject-id}"
/usr/sbin/shibd -u _shibd -g _shibd -f -p /run/shibboleth/shibd.pid
# Not apache2ctl: Debian runs it with "env -i", which would drop the configuration variables above.
export APACHE_CONFDIR=/etc/apache2
set +u; . /etc/apache2/envvars; set -u
mkdir -p "$APACHE_RUN_DIR" "$APACHE_LOCK_DIR" "$APACHE_LOG_DIR"
exec /usr/sbin/apache2 -D FOREGROUND
