FROM nginx:alpine

# The server block is a template because the shared proxy secret is injected
# at container start. Rendering happens in 40-courtpay.sh (below), not the
# stock envsubst script, so only the listed variable is substituted.
COPY nginx.conf.template /etc/nginx/courtpay/default.conf.template
COPY docker-entrypoint.d/40-courtpay.sh /docker-entrypoint.d/40-courtpay.sh
RUN chmod +x /docker-entrypoint.d/40-courtpay.sh

EXPOSE 80
