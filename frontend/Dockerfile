FROM nginx:alpine

COPY dist /usr/share/nginx/html
COPY nginx-main.conf /etc/nginx/nginx.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf

RUN mkdir -p /var/cache/nginx/media_cache && chown -R nginx:nginx /var/cache/nginx/media_cache

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
