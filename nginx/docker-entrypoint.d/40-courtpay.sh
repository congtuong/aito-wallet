#!/bin/sh
set -eu

# Optional real_ip configuration for a CDN / L4 balancer in front of nginx.
# `REAL_IP_FROM` is a comma-separated list of proxy CIDRs; empty means "trust
# no forwarded header" and `$remote_addr` stays the immediate peer.
real_ip_conf=/etc/nginx/conf.d/00-real-ip.conf
: > "$real_ip_conf"
if [ -n "${REAL_IP_FROM:-}" ]; then
    # `read` returns non-zero for a final line without a trailing newline, so
    # the stream is newline-terminated and the guard keeps values that lack
    # one. Every configured CIDR is emitted exactly once.
    printf '%s\n' "$REAL_IP_FROM" | tr ',' '\n' | while IFS= read -r cidr || [ -n "$cidr" ]; do
        cidr=$(printf '%s' "$cidr" | tr -d '[:space:]')
        if [ -n "$cidr" ]; then
            printf 'set_real_ip_from %s;\n' "$cidr" >> "$real_ip_conf"
        fi
    done
    printf 'real_ip_header X-Forwarded-For;\n' >> "$real_ip_conf"
    printf 'real_ip_recursive on;\n' >> "$real_ip_conf"
fi

# Only PROXY_AUTH_TOKEN is substituted; nginx variables ($remote_addr, …)
# are left untouched.
envsubst '${PROXY_AUTH_TOKEN}' \
    < /etc/nginx/courtpay/default.conf.template \
    > /etc/nginx/conf.d/default.conf
