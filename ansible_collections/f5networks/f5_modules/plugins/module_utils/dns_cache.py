# -*- coding: utf-8 -*-
#
# Copyright (c) 2026 F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Shared logic for the ``ltm dns cache`` modules.

The resolver, transparent and validating-resolver caches share most of their
properties. This module holds the parameter handling, comparison and REST
logic so that each of the three modules only declares what is specific to it.
"""

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import re
from uuid import uuid4

from .bigip import F5RestClient
from .common import F5ModuleError, flatten_boolean, fq_name, transform_name
from .compare import cmp_simple_list, cmp_str_with_none

LOCAL_ZONE_TYPES = [
    'deny', 'refuse', 'static', 'transparent', 'type-transparent', 'redirect',
]
RESPONSE_POLICY_ACTIONS = ['nxdomain', 'walled-garden']
ROTATE_METHODS = ['none', 'query-id']
TMSH_IDENTIFIER = re.compile(r'\A[A-Za-z0-9_./:-]+\Z')
TMSH_ZONE_NAME = re.compile(r'\A[A-Za-z0-9_.-]+\Z')
TMSH_RECORD = re.compile(r'\A[A-Za-z0-9_./:+@%= -]+\Z')


def is_clear(value):
    """Returns True when a value asks for a property to be removed."""
    return isinstance(value, str) and value in ('', 'none')


def squash(value):
    """Collapses runs of whitespace so equivalent resource records compare equal."""
    return ' '.join(str(value).split())


def format_nameserver(address, port):
    """Formats a forward zone nameserver the way the BIG-IP expects it.

    IPv4 addresses use ``address:port`` and IPv6 addresses use ``address.port``.
    """
    separator = '.' if ':' in str(address) else ':'
    return '{0}{1}{2}'.format(address, separator, port)


def clearable_string(value):
    if value is None:
        return None
    if is_clear(value):
        return ''
    return value


def _as_list(value):
    if isinstance(value, str):
        return [value]
    return list(value)


def _wants_clear(value):
    return is_clear(value) or value == []


def module_string_list(value, squash_items=False):
    if value is None:
        return None
    if not value or (len(value) == 1 and is_clear(value[0])):
        return ''
    return [squash(x) if squash_items else x for x in value]


def api_string_list(value, squash_items=False):
    if value is None:
        return None
    return [squash(x) if squash_items else x for x in _as_list(value)]


def _require_name(zone, kind):
    if 'name' not in zone:
        raise F5ModuleError(
            "A 'name' key must be provided when specifying a list of {0}.".format(kind)
        )


def _reject_duplicates(names, kind):
    seen = set()
    for name in names:
        if name in seen:
            raise F5ModuleError(
                "The {0} name '{1}' was specified more than once.".format(kind, name)
            )
        seen.add(name)


def _validate_zone_entries(value, kind, allowed):
    if not isinstance(value, list):
        raise F5ModuleError("{0} must be a list of dictionaries or a clear value.".format(kind))
    for zone in value:
        if not isinstance(zone, dict):
            raise F5ModuleError("Each entry in {0} must be a dictionary.".format(kind))
        _require_name(zone, kind)
        if not isinstance(zone['name'], str) or not zone['name']:
            raise F5ModuleError("The name in {0} must be a non-empty string.".format(kind))
        unknown = set(zone) - allowed
        if unknown:
            raise F5ModuleError(
                "Unsupported keys in {0}: {1}.".format(kind, ', '.join(sorted(str(key) for key in unknown)))
            )


def module_forward_zones(value):
    if value is None:
        return None
    if _wants_clear(value):
        return ''
    result = []
    for zone in value:
        _require_name(zone, 'forward zones')
        nameservers = []
        for ns in zone.get('nameservers') or []:
            if 'address' not in ns:
                raise F5ModuleError(
                    "An 'address' key must be provided when specifying a list of forward zone nameservers."
                )
            nameservers.append(format_nameserver(ns['address'], ns.get('port') or 53))
        result.append(dict(name=zone['name'], nameservers=sorted(nameservers)))
    _reject_duplicates([_zone_key(x['name']) for x in result], 'forward zone')
    return result


def api_forward_zones(value):
    if value is None:
        return None
    return [
        dict(name=x['name'], nameservers=sorted(y['name'] for y in x.get('nameservers', [])))
        for x in value
    ]


def usable_forward_zones(value):
    if value is None:
        return None
    return [
        dict(name=x['name'], nameservers=[dict(name=y) for y in x.get('nameservers', [])])
        for x in value
    ]


def module_local_zones(value):
    if value is None:
        return None
    if _wants_clear(value):
        return ''
    _validate_zone_entries(value, 'local zones', {'name', 'type', 'records'})
    result = []
    for zone in value:
        zone_type = zone.get('type')
        if zone_type is not None and zone_type not in LOCAL_ZONE_TYPES:
            raise F5ModuleError(
                "The local zone type must be one of: {0}.".format(', '.join(LOCAL_ZONE_TYPES))
            )
        item = dict(name=zone['name'], type=zone_type)
        if zone.get('records') is not None:
            records = zone['records']
            if _wants_clear(records):
                records = []
            if not isinstance(records, list) or not all(isinstance(record, str) for record in records):
                raise F5ModuleError("Local zone records must be a list of strings or a clear value.")
            item['records'] = sorted(squash(record) for record in records)
            if not all(TMSH_RECORD.match(record) for record in item['records']):
                raise F5ModuleError("Local zone records contain characters unsupported by the tmsh command.")
        result.append(item)
    _reject_duplicates([_zone_key(x['name']) for x in result], 'local zone')
    return result


def api_local_zones(value):
    if value is None:
        return None
    # iControl REST exposes the zone name as tmName, because name is reserved for the item key.
    result = []
    for zone in value:
        item = dict(name=zone['tmName'] if 'tmName' in zone else zone['name'], type=zone.get('type'))
        records = zone.get('records')
        if records not in (None, '', 'none', []):
            if not isinstance(records, list) or not all(isinstance(record, str) for record in records):
                raise F5ModuleError("The device returned invalid local zone records.")
            item['records'] = sorted(squash(record) for record in records)
        result.append(item)
    return result


def usable_local_zones(value):
    if value is None:
        return None
    result = []
    for zone in value:
        item = dict(tmName=zone['name'])
        if zone.get('type') is not None:
            item['type'] = zone['type']
        if 'records' in zone:
            item['records'] = zone['records']
        result.append(item)
    return result


def local_zones_tmsh_command(endpoint, partition, name, zones):
    if endpoint not in ('resolver', 'transparent', 'validating-resolver'):
        raise F5ModuleError("Unsupported DNS cache type for local zone records.")
    for label, value in (('partition', partition), ('cache name', name)):
        if not isinstance(value, str) or not TMSH_IDENTIFIER.match(value):
            raise F5ModuleError("The {0} contains characters unsupported by the tmsh command.".format(label))
        if any(part in ('', '.', '..') for part in value.strip('/').split('/')) or value.endswith('/'):
            raise F5ModuleError("The {0} contains an invalid path.".format(label))
    if name.startswith(partition + '/'):
        name = name[len(partition) + 1:]
    elif name.startswith('/' + partition + '/'):
        name = name[len(partition) + 2:]
    elif name.startswith('/'):
        raise F5ModuleError("The fully qualified cache name must be in the requested partition.")
    cache_path = '/{0}/{1}'.format(partition.strip('/'), name)
    parts = []
    for zone in zones:
        zone_name = zone['tmName']
        if not isinstance(zone_name, str) or not TMSH_ZONE_NAME.match(zone_name):
            raise F5ModuleError("The local zone name contains characters unsupported by the tmsh command.")
        body = ['name', zone_name]
        zone_type = zone.get('type')
        if zone_type is not None:
            if zone_type not in LOCAL_ZONE_TYPES:
                raise F5ModuleError("Invalid local zone type in the tmsh command.")
            body.extend(['type', zone_type])
        records = zone.get('records') or []
        if not isinstance(records, list) or not all(
            isinstance(record, str) and TMSH_RECORD.match(record) for record in records
        ):
            raise F5ModuleError("Local zone records contain characters unsupported by the tmsh command.")
        if records:
            body.extend(['records', 'add', '{{ {0} }}'.format(
                ' '.join('\\"{0}\\"'.format(record) for record in records)
            )])
        parts.append('{{ {0} }}'.format(' '.join(body)))
    return 'tmsh modify ltm dns cache {0} {1} local-zones {{ {2} }}'.format(
        endpoint, cache_path, ' '.join(parts)
    )


def module_response_policy_zones(value, partition):
    if value is None:
        return None
    if _wants_clear(value):
        return ''
    _validate_zone_entries(
        value, 'response policy zones', {'name', 'action', 'walled_garden', 'logs_and_stats_only'}
    )
    result = []
    for zone in value:
        action = zone.get('action')
        if action is not None and action not in RESPONSE_POLICY_ACTIONS:
            raise F5ModuleError(
                "The response policy zone action must be one of: {0}.".format(
                    ', '.join(RESPONSE_POLICY_ACTIONS)
                )
            )
        walled_garden = zone.get('walled_garden')
        if walled_garden is not None and (not isinstance(walled_garden, str) or not walled_garden):
            raise F5ModuleError("The response policy zone walled_garden must be a non-empty string.")
        if walled_garden is not None and '/' in walled_garden:
            raise F5ModuleError("The response policy zone walled_garden must not include a partition prefix.")
        if action == 'nxdomain' and walled_garden is not None:
            raise F5ModuleError("The walled_garden is only valid for a walled-garden action.")
        logs = zone.get('logs_and_stats_only')
        logs_and_stats_only = flatten_boolean(logs)
        if logs is not None and logs_and_stats_only is None:
            raise F5ModuleError("The response policy zone logs_and_stats_only must be a boolean.")
        result.append(dict(
            name=fq_name(partition, zone['name']),
            action=action,
            walled_garden=walled_garden,
            logs_and_stats_only=logs_and_stats_only,
        ))
    _reject_duplicates([x['name'] for x in result], 'response policy zone')
    return result


def api_response_policy_zones(value):
    if value is None:
        return None
    result = []
    for zone in value:
        walled_garden = zone.get('walledGarden')
        # The device returns the partition separately and the name without it.
        name = fq_name(zone['partition'], zone['name']) if zone.get('partition') else zone['name']
        result.append(dict(
            name=name,
            action=zone.get('action'),
            walled_garden=None if walled_garden in (None, 'none') else walled_garden,
            logs_and_stats_only=zone.get('logsAndStatsOnly'),
        ))
    return result


def usable_response_policy_zones(value):
    if value is None:
        return None
    result = []
    for zone in value:
        item = dict(name=zone['name'])
        if zone.get('action') is not None:
            item['action'] = zone['action']
        if zone.get('walled_garden') is not None:
            item['walledGarden'] = zone['walled_garden']
        if zone.get('logs_and_stats_only') is not None:
            item['logsAndStatsOnly'] = zone['logs_and_stats_only']
        result.append(item)
    return result


def _zone_key(name):
    # DNS names are case-insensitive and may or may not carry the trailing dot.
    return str(name).lower().rstrip('.')


def _same_forward_zone(want, have):
    return set(want['nameservers']) == set(have['nameservers'])


def _same_local_zone(want, have):
    if want['type'] is not None and want['type'] != have['type']:
        return False
    return 'records' not in want or set(want['records']) == set(have.get('records', []))


def _same_response_policy_zone(want, have):
    if want['action'] is not None and want['action'] != have['action']:
        return False
    if want['walled_garden'] is not None and want['walled_garden'] != have['walled_garden']:
        return False
    if want['logs_and_stats_only'] is not None and want['logs_and_stats_only'] != have['logs_and_stats_only']:
        return False
    return True


def compare_zones(want, have, key, same):
    """Compares two lists of zones.

    Returns None when nothing needs to change, an empty list when every zone is to
    be removed, and the wanted list when it differs from the configured one.
    """
    if want is None:
        return None
    if want == '':
        return [] if have else None
    wanted = dict((key(x['name']), x) for x in want)
    current = dict((key(x['name']), x) for x in have or [])
    if set(wanted) != set(current):
        return want
    for name, zone in wanted.items():
        if not same(zone, current[name]):
            return want
    return None


def _bool_property(name):
    return property(lambda self: flatten_boolean(self._values[name]))


class DnsCacheParameters(object):
    """Properties common to every parameter class of a cache module."""

    answer_default_zones = _bool_property('answer_default_zones')
    ignore_cd = _bool_property('ignore_cd')
    prefetch_key = _bool_property('prefetch_key')
    randomize_query_name_case = _bool_property('randomize_query_name_case')
    use_ipv4 = _bool_property('use_ipv4')
    use_ipv6 = _bool_property('use_ipv6')
    use_tcp = _bool_property('use_tcp')
    use_udp = _bool_property('use_udp')

    @property
    def route_domain(self):
        if self._values['route_domain'] is None:
            return None
        return fq_name(self.partition, self._values['route_domain'])


class DnsCacheModuleParameters(DnsCacheParameters):
    @property
    def description(self):
        return clearable_string(self._values['description'])

    @property
    def app_service(self):
        value = clearable_string(self._values['app_service'])
        if value is None or value == '':
            return value
        return fq_name(self.partition, value)

    @property
    def forward_zones(self):
        return module_forward_zones(self._values['forward_zones'])

    @property
    def local_zones(self):
        return module_local_zones(self._values['local_zones'])

    @property
    def response_policy_zones(self):
        return module_response_policy_zones(self._values['response_policy_zones'], self.partition)

    @property
    def root_hints(self):
        return module_string_list(self._values['root_hints'])

    @property
    def trust_anchors(self):
        return module_string_list(self._values['trust_anchors'], squash_items=True)


class DnsCacheApiParameters(DnsCacheParameters):
    @property
    def description(self):
        value = self._values['description']
        return None if value == 'none' else value

    @property
    def app_service(self):
        value = self._values['app_service']
        return None if value == 'none' else value

    @property
    def forward_zones(self):
        return api_forward_zones(self._values['forward_zones'])

    @property
    def local_zones(self):
        return api_local_zones(self._values['local_zones'])

    @property
    def response_policy_zones(self):
        return api_response_policy_zones(self._values['response_policy_zones'])

    @property
    def root_hints(self):
        return api_string_list(self._values['root_hints'])

    @property
    def trust_anchors(self):
        return api_string_list(self._values['trust_anchors'], squash_items=True)


class DnsCacheUsableChanges(DnsCacheParameters):
    @property
    def forward_zones(self):
        return usable_forward_zones(self._values['forward_zones'])

    @property
    def local_zones(self):
        return usable_local_zones(self._values['local_zones'])

    @property
    def response_policy_zones(self):
        return usable_response_policy_zones(self._values['response_policy_zones'])


class DnsCacheDifference(object):
    def __init__(self, want, have=None):
        self.want = want
        self.have = have

    def compare(self, param):
        try:
            result = getattr(self, param)
            return result
        except AttributeError:
            return self.__default(param)

    def __default(self, param):
        attr1 = getattr(self.want, param)
        try:
            attr2 = getattr(self.have, param)
            if attr1 != attr2:
                return attr1
        except AttributeError:
            return attr1

    @property
    def description(self):
        return cmp_str_with_none(self.want.description, self.have.description)

    @property
    def app_service(self):
        return cmp_str_with_none(self.want.app_service, self.have.app_service)

    @property
    def forward_zones(self):
        return compare_zones(
            self.want.forward_zones, self.have.forward_zones, _zone_key, _same_forward_zone
        )

    @property
    def local_zones(self):
        return compare_zones(
            self.want.local_zones, self.have.local_zones, _zone_key, _same_local_zone
        )

    @property
    def response_policy_zones(self):
        return compare_zones(
            self.want.response_policy_zones, self.have.response_policy_zones,
            str, _same_response_policy_zone
        )

    @property
    def root_hints(self):
        return cmp_simple_list(self.want.root_hints, self.have.root_hints)

    @property
    def trust_anchors(self):
        return cmp_simple_list(self.want.trust_anchors, self.have.trust_anchors)


class DnsCacheManager(object):
    """CRUD logic shared by the cache modules.

    Subclasses set ``endpoint`` (``resolver``, ``transparent`` or
    ``validating-resolver``) and the parameter and change classes.
    """

    endpoint = None
    parameters = None
    module_parameters = None
    api_parameters = None
    usable_changes = None
    reportable_changes = None
    difference = None

    def __init__(self, *args, **kwargs):
        self.module = kwargs.get('module', None)
        self.client = F5RestClient(**self.module.params)
        self.want = self.module_parameters(params=self.module.params)
        self.have = self.api_parameters()
        self.changes = self.usable_changes()

    def _uri(self, named=True):
        uri = "https://{0}:{1}/mgmt/tm/ltm/dns/cache/{2}/".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            self.endpoint
        )
        if named:
            uri += transform_name(self.want.partition, self.want.name)
        return uri

    def _set_changed_options(self):
        changed = {}
        for key in self.parameters.returnables:
            value = getattr(self.want, key)
            # An empty string asks for a property to be cleared, which a new cache has nothing to do for.
            if value is not None and value != '':
                changed[key] = value
        if changed:
            self.changes = self.usable_changes(params=changed)

    def _update_changed_options(self):
        diff = self.difference(self.want, self.have)
        changed = dict()
        for key in self.parameters.updatables:
            change = diff.compare(key)
            if change is not None:
                changed[key] = change
        if changed:
            self.changes = self.usable_changes(params=changed)
            return True
        return False

    def should_update(self):
        return self._update_changed_options()

    def run(self):
        changed = False
        result = dict()
        state = self.want.state

        if state == "present":
            changed = self.present()
        elif state == "absent":
            changed = self.absent()

        reportable = self.reportable_changes(params=self.changes.to_return())
        result.update(**reportable.to_return())
        result.update(dict(changed=changed))
        self._announce_deprecations(result)
        return result

    def _announce_deprecations(self, result):
        warnings = result.pop('__warnings', [])
        for warning in warnings:
            self.client.module.deprecate(
                msg=warning['msg'],
                version=warning['version']
            )

    def present(self):
        if self.exists():
            return self.update()
        else:
            return self.create()

    def exists(self):
        errors = [401, 403, 409, 500, 501, 502, 503, 504]
        resp = self.client.api.get(self._uri())
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status == 404 or 'code' in response and response['code'] == 404:
            return False
        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return True

        if resp.status in errors or 'code' in response and response['code'] in errors:
            if 'message' in response:
                raise F5ModuleError(response['message'])
            else:
                raise F5ModuleError(resp.content)

    def update(self):
        self.have = self.read_current_from_device()
        if not self.should_update():
            return False
        local_zones_plan = self._local_zones_plan()
        if self.module.check_mode:
            return True
        self.update_on_device(local_zones_plan)
        return True

    def remove(self):
        if self.module.check_mode:
            return True
        self.remove_from_device()
        if self.exists():
            raise F5ModuleError("Failed to delete the resource.")
        return True

    def create(self):
        self._set_changed_options()
        local_zones_plan = self._local_zones_plan()
        if self.module.check_mode:
            return True
        self.create_on_device(local_zones_plan)
        return True

    def _local_zones_plan(self):
        zones = self.changes.api_params().get('localZones')
        if not zones:
            return None
        existing = dict((_zone_key(zone['name']), zone) for zone in self.have.local_zones or [])
        use_tmsh = False
        for zone in zones:
            current = existing.get(_zone_key(zone['tmName']), {})
            if 'records' not in zone and 'records' in current:
                zone['records'] = current['records']
            if 'records' in zone:
                use_tmsh = True
            if 'type' not in zone and current.get('type') is not None:
                zone['type'] = current['type']
        if not use_tmsh:
            return None
        command = local_zones_tmsh_command(self.endpoint, self.want.partition, self.want.name, zones)
        return command, zones

    def _set_local_zones_via_tmsh(self, plan):
        command, zones = plan
        uri = "https://{0}:{1}/mgmt/tm/util/bash".format(
            self.client.provider['server'], self.client.provider['server_port']
        )
        success = 'F5_ANSIBLE_LOCAL_ZONES_{0}'.format(uuid4().hex)
        response = self._check(self.client.api.post(
            uri, json=dict(command='run', utilCmdArgs='-c "{0} && echo {1}"'.format(command, success))
        ))
        output = response.get('commandResult')
        if not isinstance(output, str) or success not in output.splitlines():
            raise F5ModuleError("Failed to configure local zone records: {0}".format(output))
        try:
            current = self.read_current_from_device().local_zones
        except F5ModuleError as ex:
            raise F5ModuleError("The local zone command ran, but its result could not be verified: {0}".format(ex))
        expected = [dict(name=zone['tmName'], type=zone.get('type'), records=zone.get('records', [])) for zone in zones]
        if compare_zones(expected, current, _zone_key, _same_local_zone) is not None:
            raise F5ModuleError("The local zone command ran, but the device did not return the requested zones and records.")

    def create_on_device(self, local_zones_plan=None):
        params = self.changes.api_params()
        response_policy_zones = None
        if local_zones_plan:
            params.pop('localZones')
            response_policy_zones = params.pop('responsePolicyZones', None)
        params['name'] = self.want.name
        params['partition'] = self.want.partition
        resp = self.client.api.post(self._uri(named=False), json=params)
        self._check(resp)
        if local_zones_plan:
            try:
                self._set_local_zones_via_tmsh(local_zones_plan)
                if response_policy_zones is not None:
                    self._check(self.client.api.patch(
                        self._uri(), json=dict(responsePolicyZones=response_policy_zones)
                    ))
            except F5ModuleError as ex:
                raise F5ModuleError("The cache was created, but configuring its zones failed: {0}".format(ex))
        return True

    def update_on_device(self, local_zones_plan=None):
        params = self.changes.api_params()
        if local_zones_plan:
            params.pop('localZones')
            self._set_local_zones_via_tmsh(local_zones_plan)
        if params:
            resp = self.client.api.patch(self._uri(), json=params)
            try:
                self._check(resp)
            except F5ModuleError as ex:
                if local_zones_plan:
                    raise F5ModuleError(
                        "Local zones were changed, but updating other cache properties failed: {0}".format(ex)
                    )
                raise
        return True

    def absent(self):
        if self.exists():
            return self.remove()
        return False

    def remove_from_device(self):
        response = self.client.api.delete(self._uri())
        if response.status == 200:
            return True
        raise F5ModuleError(response.content)

    def read_current_from_device(self):
        resp = self.client.api.get(self._uri())
        return self.api_parameters(params=self._check(resp))

    @staticmethod
    def _check(resp):
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return response
        raise F5ModuleError(resp.content)
