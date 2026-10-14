.PHONY: install test build clean
install:
	sudo install -D -m 644 packaging/plcbridge.example.yaml /etc/plcbridge/plcbridge.yaml
	sudo cp -r src/hass/custom_components /usr/share/hass/homeassistant/config/custom-components 2>/dev/null || true
test:
	cd src/core && python -m unittest discover -s tests -v
build:
	./packaging/build.sh
clean:
	rm -rf dist
