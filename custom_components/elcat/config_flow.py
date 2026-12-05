"""Nastavení ELCAT: adresa stanice a heslo."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import ElcatChyba, ElcatKlient, ElcatSpatneHeslo
from .const import (
    CONF_HODIN,
    CONF_NA_MAPE,
    DOMAIN,
    VYCHOZI_HODIN,
    VYCHOZI_NA_MAPE,
    VYCHOZI_PORT,
)
from .coordinator import ElcatConfigEntry

_LOGGER = logging.getLogger(__name__)

_HESLO = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _schema(vychozi: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=vychozi.get(CONF_HOST, "")): str,
            vol.Required(CONF_PORT, default=vychozi.get(CONF_PORT, VYCHOZI_PORT)): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=65535)
            ),
            vol.Required(CONF_PASSWORD): _HESLO,
        }
    )


class ElcatConfigFlow(ConfigFlow, domain=DOMAIN):
    """Přidání stanice."""

    VERSION = 1

    async def _over(self, data: Mapping[str, Any]) -> tuple[dict[str, str], str | None]:
        """Zkusí se stanicí mluvit. Vrátí chyby a verzi stanice."""
        klient = ElcatKlient(
            async_get_clientsession(self.hass), data[CONF_HOST], data[CONF_PORT], data[CONF_PASSWORD]
        )
        try:
            info = await klient.dekodery()
        except ElcatSpatneHeslo:
            return {"base": "invalid_auth"}, None
        except ElcatChyba:
            return {"base": "cannot_connect"}, None
        except Exception:
            _LOGGER.exception("Nečekaná chyba při ověření stanice")
            return {"base": "unknown"}, None
        return {}, info.get("verze")

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        chyby: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_HOST] = user_input[CONF_HOST].strip()
            await self.async_set_unique_id(f"{user_input[CONF_HOST].lower()}:{user_input[CONF_PORT]}")
            self._abort_if_unique_id_configured()
            chyby, _ = await self._over(user_input)
            if not chyby:
                return self.async_create_entry(title=f"ELCAT {user_input[CONF_HOST]}", data=user_input)
        return self.async_show_form(
            step_id="user", data_schema=_schema(user_input or {}), errors=chyby
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        chyby: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            chyby, _ = await self._over(data)
            if not chyby:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): _HESLO}),
            errors=chyby,
            description_placeholders={"host": entry.data[CONF_HOST]},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ElcatConfigEntry) -> OptionsFlow:
        return ElcatOptionsFlow()


class ElcatOptionsFlow(OptionsFlow):
    """Volby: APRS na mapě HA a jak staré stanice ukazovat."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        o = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NA_MAPE, default=o.get(CONF_NA_MAPE, VYCHOZI_NA_MAPE)): bool,
                    vol.Required(CONF_HODIN, default=o.get(CONF_HODIN, VYCHOZI_HODIN)): NumberSelector(
                        NumberSelectorConfig(min=1, max=48, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="h")
                    ),
                }
            ),
        )
