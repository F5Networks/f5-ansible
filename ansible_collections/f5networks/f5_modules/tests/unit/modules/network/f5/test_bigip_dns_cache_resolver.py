# -*- coding: utf-8 -*-
#
# Copyright: (c) 2018, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import os
import json
import pytest
import runpy
import sys

if sys.version_info < (2, 7):
    pytestmark = pytest.mark.skip("F5 Ansible modules require Python >= 2.7")

from ansible.module_utils import basic
from ansible.module_utils.basic import AnsibleModule

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_cache_resolver import (
    ApiParameters, ModuleParameters, ModuleManager, ArgumentSpec, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache import DnsCacheManager
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import Mock, patch
from ansible_collections.f5networks.f5_modules.tests.unit.modules.utils import set_module_args


fixture_path = os.path.join(os.path.dirname(__file__), 'fixtures')
fixture_data = {}


def load_fixture(name):
    path = os.path.join(fixture_path, name)

    if path in fixture_data:
        return fixture_data[path]

    with open(path) as f:
        data = f.read()

    try:
        data = json.loads(data)
    except Exception:
        pass

    fixture_data[path] = data
    return data


class TestParameters(unittest.TestCase):
    def test_module_parameters(self):
        args = dict(
            name='foo',
            answer_default_zones=True,
            route_domain=10,
        )

        p = ModuleParameters(params=args)
        assert p.name == 'foo'
        assert p.route_domain == '/Common/10'

    def test_api_parameters(self):
        args = load_fixture('load_ltm_dns_cache_resolver_1.json')

        p = ApiParameters(params=args)
        assert p.name == 'foo'
        assert p.route_domain == '/Common/0'


class TestManager(unittest.TestCase):

    def setUp(self):
        self.spec = ArgumentSpec()
        self.p1 = patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True)
        self.p2 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_cache_resolver.tmos_version')
        self.p3 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_cache_resolver.send_teem')
        self.p1.start()
        self.m2 = self.p2.start()
        self.m2.return_value = '14.1.0'
        self.m3 = self.p3.start()
        self.m3.return_value = True

    def tearDown(self):
        self.p1.stop()
        self.p2.stop()
        self.p3.stop()

    def test_create_monitor(self, *args):
        set_module_args(dict(
            name='foo',
            route_domain=20,
            partition='Common',
            provider=dict(
                server='localhost',
                password='password',
                user='admin'
            )
        ))

        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode
        )

        # Override methods in the specific type of manager
        mm = ModuleManager(module=module)
        mm.exists = Mock(side_effect=[False, True])
        mm.create_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True


PROVIDER = dict(server='localhost', password='password', user='admin')
MODULE = 'ansible_collections.f5networks.f5_modules.plugins.modules.bigip_dns_cache_resolver'
URI = 'https://localhost:443/mgmt/tm/ltm/dns/cache/resolver/'
UTILS = 'ansible_collections.f5networks.f5_modules.plugins.module_utils'

FULL_ARGS = dict(
    description='Recursive resolver',
    app_service='/Common/foo.app/foo',
    allowed_query_time=300,
    answer_default_zones=True,
    forward_zones=[dict(name='ext.example.com', nameservers=[dict(address='8.8.8.8'), dict(address='8.8.4.4', port=53)])],
    local_zones=[dict(name='internal.example.net', type='static')],
    max_concurrent_queries=2048,
    max_concurrent_tcp=40,
    max_concurrent_udp=16384,
    msg_cache_size=2097152,
    nameserver_cache_count=20000,
    nameserver_min_rtt=100,
    nameserver_ttl=1200,
    randomize_query_name_case=False,
    response_policy_zones=[
        dict(name='blocklist_rpz', action='nxdomain'),
        dict(name='tracking_rpz', action='walled-garden', walled_garden='landing.example.net', logs_and_stats_only=True),
    ],
    root_hints=['198.41.0.4', '199.9.14.201'],
    route_domain='0',
    rrset_cache_size=20971520,
    rrset_rotate='query-id',
    unwanted_query_reply_threshold=1000000,
    use_ipv4=True,
    use_ipv6=False,
    use_tcp=True,
    use_udp=True,
)

FULL_PAYLOAD = dict(
    allowedQueryTime=300,
    answerDefaultZones='yes',
    appService='/Common/foo.app/foo',
    description='Recursive resolver',
    forwardZones=[dict(name='ext.example.com', nameservers=[dict(name='8.8.4.4:53'), dict(name='8.8.8.8:53')])],
    localZones=[dict(tmName='internal.example.net', type='static')],
    maxConcurrentQueries=2048,
    maxConcurrentTcp=40,
    maxConcurrentUdp=16384,
    msgCacheSize=2097152,
    nameserverCacheCount=20000,
    nameserverMinRtt=100,
    nameserverTtl=1200,
    randomizeQueryNameCase='no',
    responsePolicyZones=[
        dict(name='/Common/blocklist_rpz', action='nxdomain'),
        dict(name='/Common/tracking_rpz', action='walled-garden', walledGarden='landing.example.net', logsAndStatsOnly='yes'),
    ],
    rootHints=['198.41.0.4', '199.9.14.201'],
    routeDomain='/Common/0',
    rrsetCacheSize=20971520,
    rrsetRotate='query-id',
    unwantedQueryReplyThreshold=1000000,
    useIpv4='yes',
    useIpv6='no',
    useTcp='yes',
    useUdp='yes',
)


class FakeResponse(object):
    def __init__(self, status=200, body=None):
        self.status = status
        self.content = body
        self._body = body or {}

    def json(self):
        return self._body


class FakeBadJson(FakeResponse):
    def json(self):
        raise ValueError('not json')


class TestAllProperties(unittest.TestCase):
    def test_module_parameters(self):
        p = ModuleParameters(params=dict(name='full', partition='Common', **FULL_ARGS))
        assert p.description == 'Recursive resolver'
        assert p.app_service == '/Common/foo.app/foo'
        assert p.allowed_query_time == 300
        assert p.answer_default_zones == 'yes'
        assert p.forward_zones == [dict(name='ext.example.com', nameservers=['8.8.4.4:53', '8.8.8.8:53'])]
        assert p.local_zones[0]['type'] == 'static'
        assert p.max_concurrent_queries == 2048
        assert p.max_concurrent_tcp == 40
        assert p.max_concurrent_udp == 16384
        assert p.msg_cache_size == 2097152
        assert p.nameserver_cache_count == 20000
        assert p.nameserver_min_rtt == 100
        assert p.nameserver_ttl == 1200
        assert p.randomize_query_name_case == 'no'
        assert [x['name'] for x in p.response_policy_zones] == ['/Common/blocklist_rpz', '/Common/tracking_rpz']
        assert p.response_policy_zones[1]['logs_and_stats_only'] == 'yes'
        assert p.root_hints == ['198.41.0.4', '199.9.14.201']
        assert p.route_domain == '/Common/0'
        assert p.rrset_cache_size == 20971520
        assert p.rrset_rotate == 'query-id'
        assert p.unwanted_query_reply_threshold == 1000000
        assert p.use_ipv4 == 'yes'
        assert p.use_ipv6 == 'no'
        assert p.use_tcp == 'yes'
        assert p.use_udp == 'yes'

    def test_api_parameters(self):
        p = ApiParameters(params=load_fixture('load_ltm_dns_cache_resolver_2.json'))
        assert p.description == 'Recursive resolver'
        assert p.app_service == '/Common/foo.app/foo'
        assert p.allowed_query_time == 300
        assert p.nameserver_min_rtt == 100
        assert p.nameserver_ttl == 1200
        assert p.forward_zones == [dict(name='ext.example.com', nameservers=['8.8.4.4:53', '8.8.8.8:53'])]
        assert p.local_zones == [dict(
            name='internal.example.net', type='static',
            records=['internal.example.net. 300 IN A 10.10.10.10'],
        )]
        assert p.response_policy_zones[1] == dict(
            name='/Common/tracking_rpz', action='walled-garden', walled_garden='landing.example.net',
            logs_and_stats_only='yes',
        )
        assert p.root_hints == ['198.41.0.4', '199.9.14.201']
        assert p.use_ipv6 == 'no'

    def test_api_parameters_of_a_default_cache(self):
        p = ApiParameters(params=load_fixture('load_ltm_dns_cache_resolver_1.json'))
        assert p.forward_zones == [
            dict(name='foo1', nameservers=['1.1.1.1:53', '2.2.2.2:53']),
            dict(name='foo2', nameservers=[]),
        ]
        assert p.local_zones is None
        assert p.response_policy_zones is None
        assert p.root_hints is None

    def test_argument_spec(self):
        spec = ArgumentSpec().argument_spec
        assert spec['rrset_rotate']['choices'] == ['none', 'query-id']
        assert spec['state']['default'] == 'present'
        assert spec['partition']['default'] == 'Common'


class TestResolverManager(unittest.TestCase):
    def setUp(self):
        self.spec = ArgumentSpec()
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch(MODULE + '.tmos_version'),
            patch(MODULE + '.send_teem'),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    def manager(self, **args):
        set_module_args(dict(name='full', provider=PROVIDER, **args))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode,
        )
        mm = ModuleManager(module=module)
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        return mm

    def existing(self, mm, fixture='load_ltm_dns_cache_resolver_2.json'):
        mm.exists = Mock(return_value=True)
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body=load_fixture(fixture)))
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))

    def patched(self, mm):
        return mm.client.api.patch.call_args[1]['json']

    def local_zone_read_sequence(self, mm, zones):
        before = load_fixture('load_ltm_dns_cache_resolver_2.json')
        after = dict(before, localZones=zones)
        mm.client.api.get = Mock(side_effect=[
            FakeResponse(status=200, body=before),
            FakeResponse(status=200, body=after),
        ])

    def test_create_sends_every_property(self):
        mm = self.manager(**FULL_ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.post.call_args[0][0] == URI
        expected = dict(FULL_PAYLOAD)
        expected.update(name='full', partition='Common')
        assert mm.client.api.post.call_args[1]['json'] == expected
        assert results['answer_default_zones'] == 'yes'
        assert results['use_ipv6'] == 'no'
        assert results['msg_cache_size'] == 2097152
        assert results['root_hints'] == ['198.41.0.4', '199.9.14.201']

    def test_create_with_only_a_name_sends_nothing_else(self):
        mm = self.manager()
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.post.call_args[1]['json'] == dict(name='full', partition='Common')

    def test_create_ignores_values_that_only_clear(self):
        mm = self.manager(description='none', local_zones='none', root_hints=['none'], forward_zones=[])
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        mm.exec_module()
        assert mm.client.api.post.call_args[1]['json'] == dict(name='full', partition='Common')

    def test_create_in_another_partition(self):
        mm = self.manager(partition='Foo', response_policy_zones=[dict(name='rpz')])
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=200, body={}))

        mm.exec_module()
        payload = mm.client.api.post.call_args[1]['json']
        assert payload['partition'] == 'Foo'
        assert payload['responsePolicyZones'] == [dict(name='/Foo/rpz')]

    def test_create_check_mode_reports_change_without_writing(self):
        mm = self.manager(_ansible_check_mode=True, **FULL_ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.post.assert_not_called()

    def test_invalid_local_zone_type_is_rejected(self):
        mm = self.manager(local_zones=[dict(name='a.example.com', type='bogus')])
        mm.exists = Mock(return_value=False)

        with pytest.raises(F5ModuleError, match='local zone type'):
            mm.exec_module()

    def test_idempotent_when_device_matches(self):
        mm = self.manager(**FULL_ARGS)
        self.existing(mm)

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_idempotent_for_a_default_cache_with_forward_zones(self):
        mm = self.manager(forward_zones=[
            dict(name='foo1', nameservers=[dict(address='2.2.2.2'), dict(address='1.1.1.1', port=53)]),
            dict(name='foo2'),
        ])
        self.existing(mm, 'load_ltm_dns_cache_resolver_1.json')

        assert mm.exec_module()['changed'] is False

    def test_update_numbers_and_booleans_send_only_the_changes(self):
        mm = self.manager(msg_cache_size=4194304, use_ipv6=True, rrset_rotate='none', max_concurrent_tcp=40)
        self.existing(mm)

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.patch.call_args[0][0] == URI + '~Common~full'
        assert self.patched(mm) == dict(msgCacheSize=4194304, useIpv6='yes', rrsetRotate='none')

    def test_update_every_scalar_property(self):
        mm = self.manager(
            description='new', app_service='/Common/bar.app/bar', allowed_query_time=100,
            answer_default_zones=False, max_concurrent_queries=1, max_concurrent_tcp=2,
            max_concurrent_udp=3, nameserver_cache_count=4, nameserver_min_rtt=8, nameserver_ttl=5,
            randomize_query_name_case=True, route_domain='10', rrset_cache_size=6,
            unwanted_query_reply_threshold=7, use_ipv4=False, use_tcp=False, use_udp=False,
        )
        self.existing(mm)

        mm.exec_module()

        assert self.patched(mm) == dict(
            description='new', appService='/Common/bar.app/bar', allowedQueryTime=100,
            answerDefaultZones='no', maxConcurrentQueries=1, maxConcurrentTcp=2,
            maxConcurrentUdp=3, nameserverCacheCount=4, nameserverMinRtt=8, nameserverTtl=5,
            randomizeQueryNameCase='yes', routeDomain='/Common/10', rrsetCacheSize=6,
            unwantedQueryReplyThreshold=7, useIpv4='no', useTcp='no', useUdp='no',
        )

    def test_update_zones_and_lists(self):
        mm = self.manager(
            forward_zones=[dict(name='other.example.com', nameservers=[dict(address='9.9.9.9')])],
            local_zones=[dict(name='internal.example.net', type='deny')],
            response_policy_zones=[dict(name='blocklist_rpz', action='walled-garden', walled_garden='lz', logs_and_stats_only=False)],
            root_hints=['198.41.0.4'],
        )
        self.existing(mm)
        self.local_zone_read_sequence(mm, [dict(
            tmName='internal.example.net', type='deny',
            records=['internal.example.net. 300 IN A 10.10.10.10'],
        )])
        mm.client.api.post = Mock(return_value=FakeResponse(
            status=200, body=dict(commandResult='F5_ANSIBLE_LOCAL_ZONES_test\n')
        ))

        with patch('ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache.uuid4',
                   return_value=Mock(hex='test')):
            mm.exec_module()

        assert self.patched(mm) == dict(
            forwardZones=[dict(name='other.example.com', nameservers=[dict(name='9.9.9.9:53')])],
            responsePolicyZones=[dict(name='/Common/blocklist_rpz', action='walled-garden', walledGarden='lz', logsAndStatsOnly='no')],
            rootHints=['198.41.0.4'],
        )
        command = mm.client.api.post.call_args[1]['json']['utilCmdArgs']
        assert 'internal.example.net. 300 IN A 10.10.10.10' in command

    def test_create_records_before_attaching_response_policy(self):
        mm = self.manager(
            local_zones=[dict(name='garden.example', type='static', records=['garden.example. 60 IN A 192.0.2.1'])],
            response_policy_zones=[dict(name='rpz.example', action='walled-garden', walled_garden='garden.example')],
        )
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(side_effect=[
            FakeResponse(status=200, body={}),
            FakeResponse(status=200, body=dict(commandResult='F5_ANSIBLE_LOCAL_ZONES_test\n')),
        ])
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body=dict(localZones=[
            dict(tmName='garden.example', type='static', records=['garden.example. 60 IN A 192.0.2.1'])
        ])))
        mm.client.api.patch = Mock(return_value=FakeResponse(status=200, body={}))
        with patch('ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache.uuid4',
                   return_value=Mock(hex='test')):
            result = mm.exec_module()
        assert result['changed'] is True
        assert result['local_zones'] == [dict(
            tmName='garden.example', type='static', records=['garden.example. 60 IN A 192.0.2.1'],
        )]
        assert mm.client.api.post.call_args_list[0][1]['json'] == dict(name='full', partition='Common')
        assert 'garden.example. 60 IN A 192.0.2.1' in mm.client.api.post.call_args_list[1][1]['json']['utilCmdArgs']
        assert self.patched(mm) == dict(responsePolicyZones=[
            dict(name='/Common/rpz.example', action='walled-garden', walledGarden='garden.example')
        ])

    def test_tmsh_failure_is_not_reported_as_success(self):
        mm = self.manager(local_zones=[dict(name='garden.example', records=['garden.example. 60 IN A 192.0.2.1'])])
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(side_effect=[
            FakeResponse(status=200, body={}),
            FakeResponse(status=200, body=dict(commandResult='tmsh failed')),
        ])
        with pytest.raises(F5ModuleError, match='cache was created.*tmsh failed'):
            mm.exec_module()

    def test_tmsh_success_requires_matching_device_state(self):
        mm = self.manager(local_zones=[dict(name='garden.example', records=['garden.example. 60 IN A 192.0.2.1'])])
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(side_effect=[
            FakeResponse(status=200, body={}),
            FakeResponse(status=200, body=dict(commandResult='F5_ANSIBLE_LOCAL_ZONES_test\n')),
        ])
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body=dict(name='full')))
        with patch('ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache.uuid4',
                   return_value=Mock(hex='test')):
            with pytest.raises(F5ModuleError, match='did not return the requested zones and records'):
                mm.exec_module()

    def test_tmsh_success_with_failed_readback_reports_uncertainty(self):
        mm = self.manager(local_zones=[dict(name='garden.example', records=['garden.example. 60 IN A 192.0.2.1'])])
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(side_effect=[
            FakeResponse(status=200, body={}),
            FakeResponse(status=200, body=dict(commandResult='F5_ANSIBLE_LOCAL_ZONES_test\n')),
        ])
        mm.client.api.get = Mock(return_value=FakeResponse(status=400, body=dict(message='read failed')))
        with patch('ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache.uuid4',
                   return_value=Mock(hex='test')):
            with pytest.raises(F5ModuleError, match='could not be verified.*read failed'):
                mm.exec_module()

    def test_update_reports_partial_change_if_rest_patch_fails(self):
        mm = self.manager(
            description='updated',
            local_zones=[dict(name='internal.example.net', records=['internal.example.net. 60 IN A 192.0.2.1'])],
        )
        self.existing(mm)
        self.local_zone_read_sequence(mm, [dict(
            tmName='internal.example.net', type='static',
            records=['internal.example.net. 60 IN A 192.0.2.1'],
        )])
        mm.client.api.post = Mock(return_value=FakeResponse(
            status=200, body=dict(commandResult='F5_ANSIBLE_LOCAL_ZONES_test\n')
        ))
        mm.client.api.patch = Mock(return_value=FakeResponse(status=400, body=dict(message='patch failed')))
        with patch('ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache.uuid4',
                   return_value=Mock(hex='test')):
            with pytest.raises(F5ModuleError, match='Local zones were changed.*patch failed'):
                mm.exec_module()

    def test_clear_records_preserves_omitted_zone_type(self):
        mm = self.manager(local_zones=[dict(name='internal.example.net', records=[])])
        self.existing(mm)
        self.local_zone_read_sequence(mm, [dict(tmName='internal.example.net', type='static')])
        mm.client.api.post = Mock(return_value=FakeResponse(
            status=200, body=dict(commandResult='F5_ANSIBLE_LOCAL_ZONES_test\n')
        ))
        with patch('ansible_collections.f5networks.f5_modules.plugins.module_utils.dns_cache.uuid4',
                   return_value=Mock(hex='test')):
            assert mm.exec_module()['changed'] is True
        command = mm.client.api.post.call_args[1]['json']['utilCmdArgs']
        assert 'name internal.example.net type static' in command
        assert 'records add' not in command
        mm.client.api.patch.assert_not_called()

    def test_local_zone_records_are_idempotent(self):
        mm = self.manager(local_zones=[dict(
            name='internal.example.net',
            records=['internal.example.net. 300 IN A 10.10.10.10'],
        )])
        self.existing(mm)
        assert mm.exec_module()['changed'] is False
        mm.client.api.post.assert_not_called()

    def test_check_mode_validates_tmsh_inputs_before_writing(self):
        mm = self.manager(
            local_zones=[dict(name='garden | id', records=['garden. 60 IN A 192.0.2.1'])],
            _ansible_check_mode=True,
        )
        mm.exists = Mock(return_value=False)
        with pytest.raises(F5ModuleError, match='local zone name'):
            mm.exec_module()
        mm.client.api.post.assert_not_called()

    def test_clear_everything_that_can_be_cleared(self):
        mm = self.manager(
            description='none', app_service='', forward_zones='none', local_zones='none',
            response_policy_zones=[], root_hints=['none'],
        )
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        assert self.patched(mm) == dict(
            description='', appService='', forwardZones=[], localZones=[],
            responsePolicyZones=[], rootHints=[],
        )

    def test_clear_is_idempotent_when_nothing_is_set(self):
        mm = self.manager(
            description='none', app_service='none', forward_zones='none', local_zones='none',
            response_policy_zones='none', root_hints=['none'],
        )
        self.existing(mm, 'load_ltm_dns_cache_resolver_1.json')
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body={'name': 'full'}))

        assert mm.exec_module()['changed'] is False

    def test_update_check_mode_reports_change_without_writing(self):
        mm = self.manager(msg_cache_size=1, _ansible_check_mode=True)
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        mm.client.api.patch.assert_not_called()

    def test_absent_when_missing_is_noop(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(return_value=False)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is False
        mm.client.api.delete.assert_not_called()

    def test_absent_removes_existing_cache(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(side_effect=[True, False])
        mm.client.api.delete = Mock(return_value=FakeResponse(status=200))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.delete.call_args[0][0] == URI + '~Common~full'

    def test_absent_check_mode_reports_change_without_writing(self):
        mm = self.manager(state='absent', _ansible_check_mode=True)
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.delete.assert_not_called()

    def test_absent_raises_when_cache_still_exists(self):
        mm = self.manager(state='absent')
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock(return_value=FakeResponse(status=200))

        with pytest.raises(F5ModuleError, match='Failed to delete'):
            mm.exec_module()

    def test_remove_from_device_error_raises(self):
        mm = self.manager(state='absent')
        mm.client.api.delete = Mock(return_value=FakeResponse(status=400, body='in use'))

        with pytest.raises(F5ModuleError, match='in use'):
            mm.remove_from_device()

    def test_exists_false_on_404_status(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=404, body={}))
        assert mm.exists() is False

    def test_exists_false_on_404_code_in_body(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body={'code': 404}))
        assert mm.exists() is False

    def test_exists_true_on_200_status(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=200, body={}))
        assert mm.exists() is True

    def test_exists_true_on_200_code_in_body(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=202, body={'code': 200}))
        assert mm.exists() is True

    def test_exists_error_with_message_raises_message(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=500, body={'message': 'broken'}))

        with pytest.raises(F5ModuleError, match='broken'):
            mm.exists()

    def test_exists_error_without_message_raises_content(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=401, body={'code': 401}))

        with pytest.raises(F5ModuleError):
            mm.exists()

    def test_exists_unhandled_status_is_falsy(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(status=418, body={}))
        assert not mm.exists()

    def test_exists_bad_json_raises(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exists()

    def test_read_current_from_device_error_raises(self):
        mm = self.manager(msg_cache_size=1)
        mm.exists = Mock(return_value=True)
        mm.client.api.get = Mock(return_value=FakeResponse(status=500, body={'message': 'boom'}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_read_current_from_device_bad_json_raises(self):
        mm = self.manager(msg_cache_size=1)
        mm.exists = Mock(return_value=True)
        mm.client.api.get = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_create_error_raises(self):
        mm = self.manager()
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(status=400, body={'message': 'bad'}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_create_bad_json_raises(self):
        mm = self.manager()
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_update_error_raises(self):
        mm = self.manager(msg_cache_size=1)
        self.existing(mm)
        mm.client.api.patch = Mock(return_value=FakeResponse(status=409, body={'code': 409}))

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_update_bad_json_raises(self):
        mm = self.manager(msg_cache_size=1)
        self.existing(mm)
        mm.client.api.patch = Mock(return_value=FakeBadJson())

        with pytest.raises(F5ModuleError):
            mm.exec_module()

    def test_deprecation_warnings_are_announced(self):
        mm = self.manager()
        mm.client.module.deprecate = Mock()
        mm._announce_deprecations({'__warnings': [{'msg': 'old option', 'version': '2.0.0'}]})
        mm.client.module.deprecate.assert_called_once_with(msg='old option', version='2.0.0')


class TestMain(unittest.TestCase):
    def setUp(self):
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch(MODULE + '.tmos_version'),
            patch(MODULE + '.send_teem'),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    def test_main_exits_with_results(self):
        set_module_args(dict(name='full', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(name='full', provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')

    @pytest.mark.filterwarnings('ignore::RuntimeWarning')
    def test_module_runs_as_a_script(self):
        set_module_args(dict(name='full', provider=PROVIDER))
        with patch(UTILS + '.icontrol.tmos_version'), patch(UTILS + '.teem.send_teem'):
            with patch.object(DnsCacheManager, 'run', return_value={'changed': False}):
                with pytest.raises(SystemExit):
                    runpy.run_module(MODULE, run_name='__main__')

    def test_invalid_rrset_rotate_is_rejected(self):
        set_module_args(dict(name='full', rrset_rotate='bogus', provider=PROVIDER))
        spec = ArgumentSpec()
        with pytest.raises(SystemExit):
            AnsibleModule(argument_spec=spec.argument_spec, supports_check_mode=spec.supports_check_mode)
