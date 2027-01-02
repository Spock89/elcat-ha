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
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)

from . import karty
from .api import ElcatChyba, ElcatKlient, ElcatSpatneHeslo
from .const import (
    CONF_DRUH,
    CONF_DRUHY,
    CONF_HLIDANE,
    CONF_HODIN,
    CONF_JEN_HOTOVE,
    CONF_JEN_ZNACKA,
    CONF_KLID,
    CONF_NA_MAPE,
    CONF_OKRUH,
    CONF_PRIJEMCI,
    CONF_ROZESTUP,
    CONF_TELEFONY,
    CONF_TICHO,
    CONF_TICHO_DO,
    CONF_TICHO_OD,
    CONF_ZNACKA,
    DRUHY_ZPRAV,
    VYCHOZI_DRUHY,
    VYCHOZI_KLID,
    DOMAIN,
    VYCHOZI_HODIN,
    VYCHOZI_NA_MAPE,
    VYCHOZI_PORT,
    VYCHOZI_PORT_SKENERU,
    SKENER,
    STANICE,
)
from .coordinator import ElcatConfigEntry
from .krabicka import KrabickaChyba, KrabickaKlient, KrabickaSpatneHeslo

_LOGGER = logging.getLogger(__name__)

_HESLO = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _schema(vychozi: Mapping[str, Any], port: int) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=vychozi.get(CONF_HOST, "")): str,
            vol.Required(CONF_PORT, default=vychozi.get(CONF_PORT, port)): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=65535)
            ),
            vol.Required(CONF_PASSWORD): _HESLO,
        }
    )


class ElcatConfigFlow(ConfigFlow, domain=DOMAIN):
    """Přidání stanice nebo skeneru."""

    VERSION = 1

    async def _over(self, data: Mapping[str, Any]) -> tuple[dict[str, str], str | None]:
        """Zkusí se zařízením mluvit. Vrátí chyby a u stanice její verzi."""
        if data.get(CONF_DRUH) == SKENER:
            return await self._over_skener(data), None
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

    async def _over_skener(self, data: Mapping[str, Any]) -> dict[str, str]:
        try:
            spojeni = await KrabickaKlient(
                async_get_clientsession(self.hass), data[CONF_HOST], data[CONF_PORT], data[CONF_PASSWORD]
            ).pripoj()
        except KrabickaSpatneHeslo:
            return {"base": "invalid_auth"}
        except KrabickaChyba:
            return {"base": "cannot_connect"}
        except Exception:
            _LOGGER.exception("Nečekaná chyba při ověření skeneru")
            return {"base": "unknown"}
        await spojeni.zavri()
        return {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=[STANICE, SKENER])

    async def async_step_stanice(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._pridej(STANICE, VYCHOZI_PORT, user_input)

    async def async_step_skener(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._pridej(SKENER, VYCHOZI_PORT_SKENERU, user_input)

    async def _pridej(self, druh: str, port: int, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        chyby: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_HOST] = user_input[CONF_HOST].strip()
            await self.async_set_unique_id(f"{user_input[CONF_HOST].lower()}:{user_input[CONF_PORT]}")
            self._abort_if_unique_id_configured()
            data = {**user_input, CONF_DRUH: druh}
            chyby, _ = await self._over(data)
            if not chyby:
                nazev = "ELCAT skener" if druh == SKENER else "ELCAT"
                return self.async_create_entry(title=f"{nazev} {user_input[CONF_HOST]}", data=data)
        return self.async_show_form(
            step_id=druh, data_schema=_schema(user_input or {}, port), errors=chyby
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

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ElcatConfigEntry) -> bool:
        return config_entry.data.get(CONF_DRUH) != SKENER

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ElcatConfigEntry) -> OptionsFlow:
        return ElcatOptionsFlow()


class ElcatOptionsFlow(OptionsFlow):
    """Volby: mapa, zprávy, hlídání APRS a karta na dashboard."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="init", menu_options=["mapa", "zpravy", "hlidani", "karta"])

    def _uloz(self, schema: vol.Schema, user_input: dict[str, Any]) -> ConfigFlowResult:
        """Uloží jen pole tohoto kroku. Vymazané pole z formuláře nepřijde
        vůbec — bez odebrání starých klíčů by se mazání tiše zahodilo."""
        klice = {str(k) for k in schema.schema}
        stare = {k: v for k, v in self.config_entry.options.items() if k not in klice}
        return self.async_create_entry(data={**stare, **user_input})

    def _formular(self, step_id: str, schema: vol.Schema, **kw: Any) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(schema, dict(self.config_entry.options)),
            **kw,
        )

    # ------------------------------------------------------------ mapa

    async def async_step_mapa(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        schema = vol.Schema(
            {
                vol.Required(CONF_NA_MAPE, default=VYCHOZI_NA_MAPE): bool,
                vol.Required(CONF_HODIN, default=VYCHOZI_HODIN): NumberSelector(
                    NumberSelectorConfig(min=1, max=48, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="h")
                ),
            }
        )
        if user_input is not None:
            return self._uloz(schema, user_input)
        return self._formular("mapa", schema)

    # ------------------------------------------------------------ zprávy

    def _telefony(self) -> list[SelectOptionDict]:
        """Telefony s aplikací HA (služby notify.mobile_app_…)."""
        sluzby = self.hass.services.async_services_for_domain("notify")
        return [
            SelectOptionDict(value=f"notify.{s}", label=s.removeprefix("mobile_app_").replace("_", " "))
            for s in sorted(sluzby) if s.startswith("mobile_app_")
        ]

    async def async_step_zpravy(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        schema = vol.Schema(
            {
                vol.Optional(CONF_PRIJEMCI): EntitySelector(EntitySelectorConfig(domain="notify", multiple=True)),
                vol.Optional(CONF_TELEFONY): SelectSelector(
                    SelectSelectorConfig(options=self._telefony(), multiple=True, custom_value=True)
                ),
                vol.Optional(CONF_DRUHY, default=VYCHOZI_DRUHY): SelectSelector(
                    SelectSelectorConfig(options=DRUHY_ZPRAV, multiple=True, translation_key="druhy",
                                         mode=SelectSelectorMode.LIST)
                ),
                vol.Optional(CONF_JEN_HOTOVE, default=True): BooleanSelector(),
                vol.Optional(CONF_JEN_ZNACKA, default=False): BooleanSelector(),
                vol.Optional(CONF_ROZESTUP, default=0): NumberSelector(
                    NumberSelectorConfig(min=0, max=240, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="min")
                ),
                vol.Optional(CONF_TICHO, default=False): BooleanSelector(),
                vol.Optional(CONF_TICHO_OD, default="22:00:00"): TimeSelector(),
                vol.Optional(CONF_TICHO_DO, default="07:00:00"): TimeSelector(),
            }
        )
        if user_input is not None:
            return self._uloz(schema, user_input)
        return self._formular("zpravy", schema)

    # ------------------------------------------------------------ hlídání

    async def async_step_hlidani(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        schema = vol.Schema(
            {
                vol.Optional(CONF_ZNACKA): TextSelector(),
                vol.Optional(CONF_HLIDANE): TextSelector(),
                vol.Optional(CONF_KLID, default=VYCHOZI_KLID): NumberSelector(
                    NumberSelectorConfig(min=0, max=48, step=0.5, mode=NumberSelectorMode.BOX, unit_of_measurement="h")
                ),
                vol.Optional(CONF_OKRUH, default=0): NumberSelector(
                    NumberSelectorConfig(min=0, max=500, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="km")
                ),
            }
        )
        if user_input is not None:
            return self._uloz(schema, user_input)
        return self._formular("hlidani", schema)

    # ------------------------------------------------------------ karta

    async def async_step_karta(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="karta", menu_options=["karta_jedna", "karta_stranka"])

    async def async_step_karta_jedna(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self._vypis("karta_jedna", "karta")

    async def async_step_karta_stranka(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self._vypis("karta_stranka", "stranka")

    def _vypis(self, step_id: str, podoba: str) -> ConfigFlowResult:
        """YAML ke zkopírování. Dashboard se za uživatele nepřepisuje —
        kreslí si ho sám. Krok se zavře tlačítkem Zpět."""
        hodin = int(self.config_entry.options.get(CONF_HODIN, VYCHOZI_HODIN))
        text = karty.vytvor(self.hass, self.config_entry.entry_id, podoba, hodin)
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Optional("yaml"): TextSelector(TextSelectorConfig(multiline=True))}),
                {"yaml": text},
            ),
            last_step=False,
        )
