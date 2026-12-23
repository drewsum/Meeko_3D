FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY web/ /usr/share/nginx/html/
# stamp script and data addresses with a hash of the contents, so caches never mix two releases
RUN cd /usr/share/nginx/html && V=$(find . -type f ! -name index.html | sort | xargs cat | md5sum | cut -c1-10) && sed -i "s/?v=dev/?v=$V/g" index.html && grep -q "main.js?v=$V" index.html
RUN chmod -R a+rX /usr/share/nginx/html
