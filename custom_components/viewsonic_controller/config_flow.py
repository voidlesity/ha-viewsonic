"""Config and options flow for the ViewSonic Controller integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol  # type: ignore
from homeassistant.config_entries import (  # type: ignore
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback  # type: ignore
from homeassistant.helpers.selector import (  # type: ignore
    BooleanSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_HOST,
    CONF_MODEL,
    CONF_NAME,
    CONF_REDUCE_TRAFFIC,
    DEFAULT_NAME,
    DEFAULT_PROJECTOR_MODEL,
    DOMAIN,
    MODELS,
)

TEXT = TextSelector()
BOOLEAN = BooleanSelector()
MODEL = SelectSelector(
    SelectSelectorConfig(options=MODELS, mode=SelectSelectorMode.DROPDOWN)
)


def _schema(defaults: dict[str, Any], include_name: bool) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, vol.UNDEFINED)): TEXT
    }
    if include_name:
        fields[
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME))
        ] = TEXT
    fields[
        vol.Required(
            CONF_MODEL, default=defaults.get(CONF_MODEL, DEFAULT_PROJECTOR_MODEL)
        )
    ] = MODEL
    fields[
        vol.Required(
            CONF_REDUCE_TRAFFIC, default=defaults.get(CONF_REDUCE_TRAFFIC, False)
        )
    ] = BOOLEAN
    return vol.Schema(fields)


class ViewSonicConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a ViewSonic projector or display."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            user_input[CONF_HOST] = user_input[CONF_HOST].strip()
            self._async_abort_entries_match({CONF_HOST: user_input[CONF_HOST]})
            return self.async_create_entry(title=user_input[CONF_NAME], data=user_input)

        return self.async_show_form(
            step_id="user", data_schema=_schema(user_input or {}, include_name=True)
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return ViewSonicOptionsFlow()


class ViewSonicOptionsFlow(OptionsFlow):
    """Change host, model and polling of an existing entry."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self.config_entry
        errors: dict[str, str] = {}

        if user_input is not None:
            user_input[CONF_HOST] = user_input[CONF_HOST].strip()
            if any(
                other.data.get(CONF_HOST) == user_input[CONF_HOST]
                for other in self.hass.config_entries.async_entries(DOMAIN)
                if other.entry_id != entry.entry_id
            ):
                errors[CONF_HOST] = "already_configured"
            else:
                # The integration reads its settings from the entry data, so apply
                # the changes there and reload to pick them up
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, **user_input}
                )
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_create_entry(data={})

        return self.async_show_form(
            step_id="init",
            data_schema=_schema(
                {**entry.data, **(user_input or {})}, include_name=False
            ),
            errors=errors,
        )
