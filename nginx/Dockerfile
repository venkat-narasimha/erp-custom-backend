FROM nginx:alpine

RUN rm /etc/nginx/conf.d/default.conf

COPY conf.d /etc/nginx/conf.d/

COPY dist/ /usr/share/nginx/html/

RUN mkdir -p /etc/nginx/ssl

EXPOSE 80 443

CMD ["nginx", "-g", "daemon off;"]
