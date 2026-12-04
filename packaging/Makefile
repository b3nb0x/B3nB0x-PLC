.PHONY: install test build clean
install:
	sudo install -D -m 644 packaging/b3nb0x-plc.example.yaml /etc/b3nb0x-plc/b3nb0x-plc.yaml
	sudo cp -r custom_components /usr/share/hass/homeassistant/config/custom-components 2>/dev/null || true
test:
	cd src/core && python -m unittest discover -s tests -v
build:
	./packaging/build.sh
clean:
	rm -rf dist
