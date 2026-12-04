# Databrix Shibboleth service provider: Apache + mod_shib in front of the SSO callback only.
# Same image locally (test IdP) and in production (DHBW/DFN-AAI metadata); configured by environment.
FROM debian:trixie-slim@sha256:a72b4433de1cf7d6bae0c4cee74d0547f58601a643b3375f070c51600d63b6b2
RUN apt-get update \
 && apt-get install -y --no-install-recommends apache2 gettext-base openssl curl ca-certificates \
      libapache2-mod-shib=3.5.0+dfsg-2+deb13u1 shibboleth-sp-utils=3.5.0+dfsg-2+deb13u1 \
 && rm -rf /var/lib/apt/lists/* /etc/shibboleth/sp-*.pem \
 && a2enmod shib proxy proxy_http headers >/dev/null \
 && a2dissite 000-default >/dev/null \
 && sed -i 's/^Listen 80$/Listen 8080/' /etc/apache2/ports.conf \
 && mkdir -p /etc/shibboleth/keys /run/shibboleth && chown _shibd:_shibd /etc/shibboleth/keys /run/shibboleth
COPY shibboleth2.xml.template attribute-map.xml /etc/shibboleth/
COPY databrix-sp.conf /etc/apache2/sites-enabled/databrix-sp.conf
COPY entrypoint.sh /usr/local/bin/sp-entrypoint
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s CMD curl -fsS http://127.0.0.1:8080/Shibboleth.sso/Metadata -o /dev/null
ENTRYPOINT ["sh", "/usr/local/bin/sp-entrypoint"]
