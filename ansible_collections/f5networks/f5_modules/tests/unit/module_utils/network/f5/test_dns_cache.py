# -*- coding: utf-8 -*-
#
# Copyright (c) 2026 F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import sys

import pytest

if sys.version_info < (2, 7):
    pytestmark = pytest.mark.skip("F5 Ansible modules require Python >= 2.7")

from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import (
    AnsibleF5Parameters, F5ModuleError
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache import (
    DnsCacheApiParameters, DnsCacheDifference, DnsCacheManager, DnsCacheModuleParameters,
    DnsCacheUsableChanges, api_forward_zones, api_local_zones, api_response_policy_zones,
    api_string_list, clearable_string, compare_zones, format_nameserver, is_clear,
    local_zones_tmsh_command, module_forward_zones, module_local_zones,
    module_response_policy_zones, module_string_list, squash, usable_forward_zones,
    usable_local_zones, usable_response_policy_zones, _assert_safe_for_tmsh_shell_command,
    _same_forward_zone, _same_local_zone, _same_response_policy_zone, _zone_key
)
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import Mock


class ModuleParams(DnsCacheModuleParameters, AnsibleF5Parameters):
    api_map = {}


class ApiParams(DnsCacheApiParameters, AnsibleF5Parameters):
    api_map = {}


class UsableParams(DnsCacheUsableChanges, AnsibleF5Parameters):
    api_map = {}


class ManagerUsableParams(DnsCacheUsableChanges, AnsibleF5Parameters):
    # Minimal stand-in for a real module's UsableChanges class, with just enough
    # api_attributes/api_map to exercise DnsCacheManager.create_on_device() and
    # update_on_device() directly, without depending on any specific module.
    api_map = {'localZones': 'local_zones'}
    api_attributes = ['description', 'localZones']


class TestSimpleHelpers:
    def test_is_clear(self):
        assert is_clear('') is True
        assert is_clear('none') is True
        assert is_clear('foo') is False
        assert is_clear(None) is False
        assert is_clear([]) is False
        assert is_clear(['none']) is False

    def test_squash(self):
        assert squash('a.example.  300   IN\tA  1.1.1.1 ') == 'a.example. 300 IN A 1.1.1.1'

    def test_format_nameserver(self):
        assert format_nameserver('1.2.3.4', 53) == '1.2.3.4:53'
        assert format_nameserver('2001::1', 53) == '2001::1.53'

    def test_clearable_string(self):
        assert clearable_string(None) is None
        assert clearable_string('none') == ''
        assert clearable_string('') == ''
        assert clearable_string('text') == 'text'

    def test_module_string_list(self):
        assert module_string_list(None) is None
        assert module_string_list([]) == ''
        assert module_string_list(['none']) == ''
        assert module_string_list(['']) == ''
        assert module_string_list(['a', 'b']) == ['a', 'b']
        assert module_string_list(['a  b'], squash_items=True) == ['a b']

    def test_api_string_list(self):
        assert api_string_list(None) is None
        assert api_string_list('a') == ['a']
        assert api_string_list(['a', 'b']) == ['a', 'b']
        assert api_string_list(['a  b'], squash_items=True) == ['a b']

    def test_zone_key_ignores_case_and_trailing_dot(self):
        assert _zone_key('Example.COM.') == 'example.com'


class TestForwardZones:
    def test_module_unset_and_clear(self):
        assert module_forward_zones(None) is None
        for value in ['none', '', []]:
            assert module_forward_zones(value) == ''

    def test_module_zones_are_normalized(self):
        result = module_forward_zones([
            dict(name='a.example.com', nameservers=[
                dict(address='2.2.2.2', port=5353), dict(address='1.1.1.1'), dict(address='3.3.3.3', port=None)
            ]),
            dict(name='b.example.com'),
            dict(name='c.example.com', nameservers=[dict(address='2001::1', port=53)]),
        ])
        assert result == [
            dict(name='a.example.com', nameservers=['1.1.1.1:53', '2.2.2.2:5353', '3.3.3.3:53']),
            dict(name='b.example.com', nameservers=[]),
            dict(name='c.example.com', nameservers=['2001::1.53']),
        ]

    def test_module_zone_without_name_raises(self):
        with pytest.raises(F5ModuleError, match="'name' key"):
            module_forward_zones([dict(nameservers=[])])

    def test_module_nameserver_without_address_raises(self):
        with pytest.raises(F5ModuleError, match="'address' key"):
            module_forward_zones([dict(name='a.example.com', nameservers=[dict(port=53)])])

    def test_module_duplicate_zone_raises(self):
        with pytest.raises(F5ModuleError, match='more than once'):
            module_forward_zones([dict(name='a.example.com'), dict(name='A.example.com.')])

    def test_api_zones(self):
        assert api_forward_zones(None) is None
        result = api_forward_zones([
            dict(name='a.example.com', nameservers=[dict(name='2.2.2.2:53'), dict(name='1.1.1.1:53')]),
            dict(name='b.example.com'),
        ])
        assert result == [
            dict(name='a.example.com', nameservers=['1.1.1.1:53', '2.2.2.2:53']),
            dict(name='b.example.com', nameservers=[]),
        ]

    def test_usable_zones(self):
        assert usable_forward_zones(None) is None
        assert usable_forward_zones([dict(name='a.example.com', nameservers=['1.1.1.1:53']), dict(name='b.example.com')]) == [
            dict(name='a.example.com', nameservers=[dict(name='1.1.1.1:53')]),
            dict(name='b.example.com', nameservers=[]),
        ]


class TestLocalZones:
    def test_module_unset_and_clear(self):
        assert module_local_zones(None) is None
        for value in ['none', '', []]:
            assert module_local_zones(value) == ''

    def test_module_zones_are_normalized(self):
        result = module_local_zones([
            dict(name='a.example.com', type='static'),
            dict(name='b.example.com', records=None),
            dict(name='c.example.com'),
        ])
        assert result == [
            dict(name='a.example.com', type='static'),
            dict(name='b.example.com', type=None),
            dict(name='c.example.com', type=None),
        ]

    def test_module_records_are_rejected(self):
        with pytest.raises(F5ModuleError, match='cannot be set through the REST API'):
            module_local_zones([dict(name='a.example.com', records=['a.example.com. 60 IN A 1.1.1.1'])])

    def test_module_zone_without_name_raises(self):
        with pytest.raises(F5ModuleError, match="'name' key"):
            module_local_zones([dict(type='static')])

    def test_module_invalid_type_raises(self):
        with pytest.raises(F5ModuleError, match='local zone type must be one of'):
            module_local_zones([dict(name='a.example.com', type='bogus')])

    def test_module_duplicate_zone_raises(self):
        with pytest.raises(F5ModuleError, match='more than once'):
            module_local_zones([dict(name='a.example.com'), dict(name='A.EXAMPLE.com.')])

    def test_api_zones(self):
        assert api_local_zones(None) is None
        result = api_local_zones([
            dict(name='a.example.com', type='static'),
            dict(tmName='b.example.com', type='redirect', records=['b.example.com. 60 IN A 2.2.2.2']),
            dict(tmName='c.example.com'),
        ])
        assert result == [
            dict(name='a.example.com', type='static'),
            dict(name='b.example.com', type='redirect'),
            dict(name='c.example.com', type=None),
        ]

    def test_usable_zones(self):
        assert usable_local_zones(None) is None
        assert usable_local_zones([
            dict(name='a.example.com', type='static'),
            dict(name='b.example.com', type=None),
        ]) == [
            dict(tmName='a.example.com', type='static'),
            dict(tmName='b.example.com'),
        ]


class TestTmshShellGuard:
    @pytest.mark.parametrize('bad_char', ['"', '\\', '`', '$', ';', '\n', '\r'])
    def test_rejects_forbidden_characters(self, bad_char):
        with pytest.raises(F5ModuleError, match='not allowed'):
            _assert_safe_for_tmsh_shell_command('a{0}b'.format(bad_char), 'local zone name')

    def test_allows_normal_values(self):
        # Should not raise.
        _assert_safe_for_tmsh_shell_command('a.example.com', 'local zone name')


class TestLocalZonesTmshCommand:
    def test_builds_command_with_type_only(self):
        command = local_zones_tmsh_command('resolver', 'full', 'Common', [
            dict(name='a.example.com', type='static'),
        ])
        assert command == (
            'tmsh modify ltm dns cache resolver /Common/full local-zones '
            '{ { name a.example.com type static } }'
        )

    def test_builds_command_with_multiple_zones_and_no_type(self):
        command = local_zones_tmsh_command('transparent', 'full', 'Common', [
            dict(name='a.example.com'),
            dict(name='b.example.com', type='deny'),
        ])
        assert command == (
            'tmsh modify ltm dns cache transparent /Common/full local-zones '
            '{ { name a.example.com } { name b.example.com type deny } }'
        )

    def test_builds_command_with_records(self):
        command = local_zones_tmsh_command('validating-resolver', 'full', 'Common', [
            dict(name='a.example.com', type='static', records=['a.example.com. 60 IN A 1.1.1.1']),
        ])
        assert command == (
            'tmsh modify ltm dns cache validating-resolver /Common/full local-zones '
            '{ { name a.example.com type static records add { \\"a.example.com. 60 IN A 1.1.1.1\\" } } }'
        )

    def test_rejects_unsafe_resource_name(self):
        with pytest.raises(F5ModuleError, match='not allowed'):
            local_zones_tmsh_command('resolver', 'full"; rm -rf /', 'Common', [dict(name='a.example.com')])

    def test_rejects_unsafe_zone_name(self):
        with pytest.raises(F5ModuleError, match='not allowed'):
            local_zones_tmsh_command('resolver', 'full', 'Common', [dict(name='a`b`.example.com')])

    def test_rejects_unsafe_record(self):
        with pytest.raises(F5ModuleError, match='not allowed'):
            local_zones_tmsh_command('resolver', 'full', 'Common', [
                dict(name='a.example.com', records=['$(whoami)']),
            ])


class FakeManagerResponse(object):
    def __init__(self, status=200, body=None):
        self.status = status
        self.content = body
        self._body = body or {}

    def json(self):
        return self._body


class ConcreteManager(DnsCacheManager):
    endpoint = 'resolver'
    module_parameters = ModuleParams
    api_parameters = ApiParams
    usable_changes = ManagerUsableParams


class TestDnsCacheManagerLocalZonesTmsh:
    def manager(self):
        module = Mock(params=dict(provider=dict(server='localhost', server_port=443)), check_mode=False)
        mm = ConcreteManager(module=module)
        mm.want = ModuleParams(params=dict(name='full', partition='Common'))
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        return mm

    def test_extract_local_zones_for_tmsh_returns_none_when_absent(self):
        mm = self.manager()
        params = dict(description='x')
        assert mm._extract_local_zones_for_tmsh(params) is None
        assert params == dict(description='x')

    def test_extract_local_zones_for_tmsh_returns_none_when_empty_list(self):
        mm = self.manager()
        params = dict(localZones=[])
        assert mm._extract_local_zones_for_tmsh(params) is None
        assert params == dict(localZones=[])

    def test_extract_local_zones_for_tmsh_pulls_zones_out_of_params(self):
        mm = self.manager()
        params = dict(description='x', localZones=[dict(tmName='a.example.com', type='static')])
        zones = mm._extract_local_zones_for_tmsh(params)
        assert zones == [dict(name='a.example.com', type='static', records=[])]
        assert params == dict(description='x')

    def test_set_local_zones_via_tmsh_posts_to_util_bash(self):
        mm = self.manager()
        mm.client.api.post = Mock(return_value=FakeManagerResponse(status=200, body={'commandResult': ''}))
        mm._set_local_zones_via_tmsh([dict(name='a.example.com', type='static')])
        uri, kwargs = mm.client.api.post.call_args
        assert uri[0] == 'https://localhost:443/mgmt/tm/util/bash'
        assert 'local-zones' in kwargs['json']['utilCmdArgs']

    def test_set_local_zones_via_tmsh_raises_on_syntax_error(self):
        mm = self.manager()
        mm.client.api.post = Mock(
            return_value=FakeManagerResponse(status=200, body={'commandResult': 'Syntax Error: bad'})
        )
        with pytest.raises(F5ModuleError, match='Syntax Error'):
            mm._set_local_zones_via_tmsh([dict(name='a.example.com')])

    def test_create_on_device_without_local_zones_posts_once(self):
        mm = self.manager()
        mm.changes = ManagerUsableParams(params=dict(description='x'))
        mm.client.api.post = Mock(return_value=FakeManagerResponse(status=200, body={}))
        assert mm.create_on_device() is True
        assert mm.client.api.post.call_count == 1
        assert mm.client.api.post.call_args[1]['json'] == dict(description='x', name='full', partition='Common')

    def test_create_on_device_with_local_zones_uses_tmsh_ordering(self):
        mm = self.manager()
        mm.changes = ManagerUsableParams(params=dict(
            description='x', local_zones=[dict(name='a.example.com', type='static')],
        ))
        mm.client.api.post = Mock(side_effect=[
            FakeManagerResponse(status=200, body={}),
            FakeManagerResponse(status=200, body={'commandResult': ''}),
        ])
        mm.client.api.patch = Mock(return_value=FakeManagerResponse(status=200, body={}))
        assert mm.create_on_device() is True
        # First call creates the minimal resource, second writes local zones via tmsh.
        assert mm.client.api.post.call_args_list[0][1]['json'] == dict(name='full', partition='Common')
        assert mm.client.api.post.call_args_list[1][0][0] == 'https://localhost:443/mgmt/tm/util/bash'
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='x')

    def test_update_on_device_with_local_zones_uses_tmsh_ordering(self):
        mm = self.manager()
        mm.changes = ManagerUsableParams(params=dict(
            description='x', local_zones=[dict(name='a.example.com', type='static')],
        ))
        mm.client.api.patch = Mock(return_value=FakeManagerResponse(status=200, body={}))
        mm.client.api.post = Mock(return_value=FakeManagerResponse(status=200, body={'commandResult': ''}))
        assert mm.update_on_device() is True
        # PATCH (response policy zones / other properties) happens before tmsh local zones.
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='x')
        assert mm.client.api.post.call_args[0][0] == 'https://localhost:443/mgmt/tm/util/bash'

    def test_update_on_device_without_local_zones_skips_tmsh(self):
        mm = self.manager()
        mm.changes = ManagerUsableParams(params=dict(description='x'))
        mm.client.api.patch = Mock(return_value=FakeManagerResponse(status=200, body={}))
        mm.client.api.post = Mock()
        assert mm.update_on_device() is True
        mm.client.api.post.assert_not_called()


class TestResponsePolicyZones:
    def test_module_unset_and_clear(self):
        assert module_response_policy_zones(None, 'Common') is None
        for value in ['none', '', []]:
            assert module_response_policy_zones(value, 'Common') == ''

    def test_module_zones_are_normalized(self):
        result = module_response_policy_zones([
            dict(name='rpz1', action='nxdomain'),
            dict(name='/Foo/rpz2', action='walled-garden', walled_garden='landing.example.net', logs_and_stats_only=True),
            dict(name='rpz3', logs_and_stats_only=False),
            dict(name='rpz4'),
        ], 'Common')
        assert result == [
            dict(name='/Common/rpz1', action='nxdomain', walled_garden=None, logs_and_stats_only=None),
            dict(name='/Foo/rpz2', action='walled-garden', walled_garden='landing.example.net', logs_and_stats_only='yes'),
            dict(name='/Common/rpz3', action=None, walled_garden=None, logs_and_stats_only='no'),
            dict(name='/Common/rpz4', action=None, walled_garden=None, logs_and_stats_only=None),
        ]

    def test_module_zone_without_name_raises(self):
        with pytest.raises(F5ModuleError, match="'name' key"):
            module_response_policy_zones([dict(action='nxdomain')], 'Common')

    def test_module_invalid_action_raises(self):
        with pytest.raises(F5ModuleError, match='action must be one of'):
            module_response_policy_zones([dict(name='rpz1', action='bogus')], 'Common')

    def test_module_duplicate_zone_raises(self):
        with pytest.raises(F5ModuleError, match='more than once'):
            module_response_policy_zones([dict(name='rpz1'), dict(name='/Common/rpz1')], 'Common')

    def test_api_zones(self):
        assert api_response_policy_zones(None) is None
        result = api_response_policy_zones([
            dict(name='rpz1', partition='Common', action='nxdomain'),
            dict(name='/Common/rpz2', action='walled-garden', walledGarden='landing.example.net', logsAndStatsOnly='yes'),
            dict(name='/Common/rpz3', action='nxdomain', walledGarden='none', logsAndStatsOnly='no'),
        ])
        assert result == [
            dict(name='/Common/rpz1', action='nxdomain', walled_garden=None, logs_and_stats_only=None),
            dict(name='/Common/rpz2', action='walled-garden', walled_garden='landing.example.net', logs_and_stats_only='yes'),
            dict(name='/Common/rpz3', action='nxdomain', walled_garden=None, logs_and_stats_only='no'),
        ]

    def test_usable_zones(self):
        assert usable_response_policy_zones(None) is None
        assert usable_response_policy_zones([
            dict(name='/Common/rpz1', action='walled-garden', walled_garden='landing.example.net', logs_and_stats_only='yes'),
            dict(name='/Common/rpz2', action=None, walled_garden=None, logs_and_stats_only=None),
        ]) == [
            dict(name='/Common/rpz1', action='walled-garden', walledGarden='landing.example.net', logsAndStatsOnly='yes'),
            dict(name='/Common/rpz2'),
        ]


class TestCompareZones:
    def forward(self, *items):
        return [dict(name=n, nameservers=list(ns)) for n, ns in items]

    def compare(self, want, have):
        return compare_zones(want, have, _zone_key, _same_forward_zone)

    def test_unset_wants_nothing(self):
        assert self.compare(None, self.forward(('a', ['1.1.1.1:53']))) is None

    def test_clear_with_nothing_configured_is_noop(self):
        assert self.compare('', None) is None
        assert self.compare('', []) is None

    def test_clear_removes_configured_zones(self):
        assert self.compare('', self.forward(('a', []))) == []

    def test_new_zones_when_none_configured(self):
        want = self.forward(('a', ['1.1.1.1:53']))
        assert self.compare(want, None) == want

    def test_different_zone_names(self):
        want = self.forward(('a', []))
        assert self.compare(want, self.forward(('b', []))) == want

    def test_added_and_removed_zones(self):
        want = self.forward(('a', []), ('b', []))
        assert self.compare(want, self.forward(('a', []))) == want
        assert self.compare(self.forward(('a', [])), self.forward(('a', []), ('b', []))) == self.forward(('a', []))

    def test_same_zones_in_different_order_and_case(self):
        want = self.forward(('A.example.', ['1.1.1.1:53']), ('b.example', ['2.2.2.2:53']))
        have = self.forward(('b.example.', ['2.2.2.2:53']), ('a.example', ['1.1.1.1:53']))
        assert self.compare(want, have) is None

    def test_different_nameservers(self):
        want = self.forward(('a', ['1.1.1.1:53']))
        assert self.compare(want, self.forward(('a', ['2.2.2.2:53']))) == want

    def test_local_zone_comparison(self):
        def compare(want, have):
            return compare_zones(want, have, _zone_key, _same_local_zone)

        have = [dict(name='a', type='static')]
        assert compare([dict(name='a', type='static')], have) is None
        assert compare([dict(name='a', type=None)], have) is None
        assert compare([dict(name='a', type='deny')], have) == [dict(name='a', type='deny')]
        assert compare([dict(name='b', type='static')], have) == [dict(name='b', type='static')]

    def test_response_policy_zone_comparison(self):
        def compare(want, have):
            return compare_zones(want, have, str, _same_response_policy_zone)

        def zone(action=None, walled_garden=None, logs=None):
            return dict(name='/Common/r', action=action, walled_garden=walled_garden, logs_and_stats_only=logs)

        have = [zone('walled-garden', 'lz', 'no')]
        assert compare([zone('walled-garden', 'lz', 'no')], have) is None
        assert compare([zone()], have) is None
        assert compare([zone('nxdomain')], have) == [zone('nxdomain')]
        assert compare([zone(walled_garden='other')], have) == [zone(walled_garden='other')]
        assert compare([zone(logs='yes')], have) == [zone(logs='yes')]


class TestParameterMixins:
    def test_boolean_properties_are_flattened(self):
        p = ModuleParams(params=dict(
            answer_default_zones=True, ignore_cd=False, prefetch_key=True, randomize_query_name_case=False,
            use_ipv4=True, use_ipv6=False, use_tcp=True, use_udp=False,
        ))
        assert p.answer_default_zones == 'yes'
        assert p.ignore_cd == 'no'
        assert p.prefetch_key == 'yes'
        assert p.randomize_query_name_case == 'no'
        assert p.use_ipv4 == 'yes'
        assert p.use_ipv6 == 'no'
        assert p.use_tcp == 'yes'
        assert p.use_udp == 'no'

    def test_unset_boolean_properties_are_none(self):
        assert ModuleParams(params=dict(name='foo')).use_tcp is None

    def test_route_domain_is_fully_qualified(self):
        assert ModuleParams(params=dict(route_domain='10', partition='Foo')).route_domain == '/Foo/10'
        assert ApiParams(params=dict(route_domain='/Common/0')).route_domain == '/Common/0'
        assert ModuleParams(params=dict(name='foo')).route_domain is None

    def test_module_parameters(self):
        p = ModuleParams(params=dict(
            partition='Common', description='none', app_service='', root_hints=['1.1.1.1'],
            trust_anchors=['a.  IN DS 1'],
            forward_zones=[dict(name='a.example.com')], local_zones=[dict(name='b.example.com')],
            response_policy_zones=[dict(name='rpz')],
        ))
        assert p.description == ''
        assert p.app_service == ''
        assert p.root_hints == ['1.1.1.1']
        assert p.trust_anchors == ['a. IN DS 1']
        assert p.forward_zones == [dict(name='a.example.com', nameservers=[])]
        assert p.local_zones == [dict(name='b.example.com', type=None)]
        assert p.response_policy_zones == [dict(name='/Common/rpz', action=None, walled_garden=None, logs_and_stats_only=None)]

    def test_module_trust_anchors_clear(self):
        assert ModuleParams(params=dict(trust_anchors=['none'])).trust_anchors == ''

    def test_api_parameters(self):
        p = ApiParams(params=dict(
            root_hints=['1.1.1.1'], trust_anchors=['a.  IN DS 1'],
            forward_zones=[dict(name='a.example.com')], local_zones=[dict(name='b.example.com')],
            response_policy_zones=[dict(name='/Common/rpz')],
        ))
        assert p.root_hints == ['1.1.1.1']
        assert p.trust_anchors == ['a. IN DS 1']
        assert p.forward_zones == [dict(name='a.example.com', nameservers=[])]
        assert p.local_zones == [dict(name='b.example.com', type=None)]
        assert p.response_policy_zones == [dict(name='/Common/rpz', action=None, walled_garden=None, logs_and_stats_only=None)]

    def test_api_parameters_unset(self):
        p = ApiParams(params=dict(name='foo'))
        assert p.root_hints is None
        assert p.forward_zones is None
        assert p.local_zones is None
        assert p.response_policy_zones is None

    def test_usable_changes(self):
        p = UsableParams(params=dict(
            forward_zones=[dict(name='a.example.com', nameservers=['1.1.1.1:53'])],
            local_zones=[dict(name='b.example.com', type='static')],
            response_policy_zones=[dict(name='/Common/rpz', action='nxdomain', walled_garden=None)],
        ))
        assert p.forward_zones == [dict(name='a.example.com', nameservers=[dict(name='1.1.1.1:53')])]
        assert p.local_zones == [dict(tmName='b.example.com', type='static')]
        assert p.response_policy_zones == [dict(name='/Common/rpz', action='nxdomain')]


class TestDifference:
    def diff(self, want, have):
        return DnsCacheDifference(ModuleParams(params=want), ApiParams(params=have))

    def test_strings(self):
        d = self.diff(dict(description='new', app_service='none'), dict(description='old', app_service='/Common/a.app/a'))
        assert d.compare('description') == 'new'
        assert d.compare('app_service') == ''

    def test_strings_unset_and_already_clear(self):
        d = self.diff(dict(description='none'), dict(name='foo'))
        assert d.compare('description') is None
        assert d.compare('app_service') is None

    def test_lists(self):
        d = self.diff(
            dict(root_hints=['1.1.1.1'], trust_anchors=['a. IN DS 1']),
            dict(root_hints=['2.2.2.2'], trust_anchors=['a.  IN DS 1']),
        )
        assert d.compare('root_hints') == ['1.1.1.1']
        assert d.compare('trust_anchors') is None

    def test_lists_clear(self):
        d = self.diff(dict(trust_anchors=['none']), dict(trust_anchors=['a.  IN DS 1']))
        assert d.compare('trust_anchors') == []

    def test_zones(self):
        d = self.diff(
            dict(
                forward_zones=[dict(name='a.example.com', nameservers=[dict(address='1.1.1.1')])],
                local_zones=[dict(name='b.example.com', type='static')],
                response_policy_zones=[dict(name='rpz', action='nxdomain')],
                partition='Common',
            ),
            dict(
                forward_zones=[dict(name='a.example.com', nameservers=[dict(name='1.1.1.1:53')])],
                local_zones=[dict(name='b.example.com', type='deny')],
                response_policy_zones=[dict(name='/Common/rpz', action='nxdomain')],
            ),
        )
        assert d.compare('forward_zones') is None
        assert d.compare('local_zones') == [dict(name='b.example.com', type='static')]
        assert d.compare('response_policy_zones') is None

    def test_default_comparison(self):
        d = self.diff(dict(use_tcp=False, use_udp=True), dict(use_tcp='yes', use_udp='yes'))
        assert d.compare('use_tcp') == 'no'
        assert d.compare('use_udp') is None

    def test_default_comparison_without_matching_attribute_on_have(self):
        d = DnsCacheDifference(ModuleParams(params=dict(use_tcp=False)), have=object())
        assert d.compare('use_tcp') == 'no'
