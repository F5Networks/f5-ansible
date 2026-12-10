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

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import (
    ApiParameters, Difference, ModuleParameters, ModuleManager, ReportableChanges, ArgumentSpec, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import MagicMock, Mock, patch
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
            name='foobar',
            region_members=[
                dict(
                    country='Poland',
                    negate=True
                ),
                dict(
                    datacenter='bazcenter'
                )
            ],
            partition='Common'
        )

        p = ModuleParameters(params=args)
        assert p.name == 'foobar'
        assert p.partition == 'Common'
        assert p.region_members == ['not country PL', 'datacenter /Common/bazcenter']

    def test_api_parameters(self):
        args = dict(
            name='foobar',
            region_members=[
                dict(
                    name='not country PL'
                ),
                dict(
                    name='datacenter /Common/bazcenter'
                )
            ],
            partition='Common'
        )

        p = ApiParameters(params=args)
        assert p.name == 'foobar'
        assert p.partition == 'Common'
        assert p.region_members == ['not country PL', 'datacenter /Common/bazcenter']

    def test_module_parameters_with_spaces_in_region_member_datacenter(self):
        """Test that region members with spaces in datacenter names are properly formatted."""
        args = dict(
            name='foobar',
            region_members=[
                dict(
                    datacenter='baz center'
                )
            ],
            partition='Common'
        )

        p = ModuleParameters(params=args)
        assert p.name == 'foobar'
        # The value should include the partition and the datacenter name with literal spaces
        assert 'datacenter /Common/baz center' in p.region_members[0]

    def test_module_parameters_with_spaces_in_state(self):
        """Test that region members with spaces in state names are properly formatted."""
        args = dict(
            name='My Region',
            region_members=[
                dict(
                    country='United States',
                    state='North Carolina'
                )
            ],
            partition='Common'
        )

        p = ModuleParameters(params=args)
        assert p.name == 'My Region'
        # State value should have the country code and state
        assert any('state North Carolina' in member for member in p.region_members)

    def test_module_parameters_with_spaces_in_pool(self):
        """Test that region members with spaces in pool names are properly formatted."""
        args = dict(
            name='region with spaces',
            region_members=[
                dict(
                    pool='my pool name'
                )
            ],
            partition='Common'
        )

        p = ModuleParameters(params=args)
        assert p.name == 'region with spaces'
        # Pool name should be formatted with partition and literal spaces (escaping happens in UsableChanges)
        assert 'pool /Common/my pool name' in p.region_members[0]

    def test_module_parameters_strips_external_quotes_from_name(self):
        """Test that external quotes passed in region name are properly stripped."""
        args = dict(
            name='"Test Quoted Name"',
            partition='Common'
        )
        p = ModuleParameters(params=args)
        assert p.name == 'Test Quoted Name'

    def test_module_parameters_name_none(self):
        """Test that name returns None when not provided."""
        args = dict(
            partition='Common'
        )
        p = ModuleParameters(params=args)
        assert p.name is None


class TestEscapeSpaces(unittest.TestCase):
    """Test the escape_spaces function to ensure proper quoting of values with spaces."""

    def test_escape_spaces_state_with_spaces(self):
        """Test that state values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'state North Carolina'
        result = UsableChanges.escape_spaces(item)
        assert result == 'state \\"North Carolina\\"'

    def test_escape_spaces_state_without_spaces(self):
        """Test that state values without spaces are not modified."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'state CA'
        result = UsableChanges.escape_spaces(item)
        assert result == 'state CA'

    def test_escape_spaces_datacenter_with_spaces(self):
        """Test that datacenter values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'datacenter /Common/My Data Center'
        result = UsableChanges.escape_spaces(item)
        assert result == 'datacenter \\"/Common/My Data Center\\"'

    def test_escape_spaces_pool_with_spaces(self):
        """Test that pool values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'pool /Common/My Pool'
        result = UsableChanges.escape_spaces(item)
        assert result == 'pool \\"/Common/My Pool\\"'

    def test_escape_spaces_region_with_spaces(self):
        """Test that region values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'region /Common/My Region'
        result = UsableChanges.escape_spaces(item)
        assert result == 'region \\"/Common/My Region\\"'

    def test_escape_spaces_geoip_isp_with_spaces(self):
        """Test that geoip-isp values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'geoip-isp My ISP Provider'
        result = UsableChanges.escape_spaces(item)
        assert result == 'geoip-isp \\"My ISP Provider\\"'

    def test_escape_spaces_continent_with_spaces(self):
        """Test that continent values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'continent North America'
        result = UsableChanges.escape_spaces(item)
        assert result == 'continent \\"North America\\"'

    def test_escape_spaces_country_with_spaces(self):
        """Test that country values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'country United States'
        result = UsableChanges.escape_spaces(item)
        assert result == 'country \\"United States\\"'

    def test_escape_spaces_no_matching_key(self):
        """Test that items without recognized keys are returned unmodified."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'unknown value with spaces'
        result = UsableChanges.escape_spaces(item)
        assert result == 'unknown value with spaces'

    def test_escape_spaces_negate_state_with_spaces(self):
        """Test that negate prefixed state values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'not state South Carolina'
        result = UsableChanges.escape_spaces(item)
        assert result == 'not state \\"South Carolina\\"'

    def test_escape_spaces_negate_datacenter_with_spaces(self):
        """Test that negate prefixed datacenter values with spaces are escape-quoted."""
        from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region import UsableChanges
        item = 'not datacenter /Common/My DC'
        result = UsableChanges.escape_spaces(item)
        assert result == 'not datacenter \\"/Common/My DC\\"'


class TestManager(unittest.TestCase):

    def setUp(self):
        self.spec = ArgumentSpec()
        self.p1 = patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True)
        self.p2 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region.tmos_version')
        self.p3 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region.send_teem')
        self.p1.start()
        self.m2 = self.p2.start()
        self.m2.return_value = '14.1.0'
        self.m3 = self.p3.start()
        self.m3.return_value = True

    def tearDown(self):
        self.p1.stop()
        self.p2.stop()
        self.p3.stop()

    def test_create_topology_region(self, *args):
        set_module_args(dict(
            name='foobar',
            region_members=[
                dict(
                    country='Poland',
                    negate=True
                ),
                dict(
                    datacenter='bazcenter'
                )
            ],
            partition='Common',
            provider=dict(
                server='localhost',
                password='password',
                user='admin'
            )
        )
        )

        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode
        )

        # Override methods in the specific type of manager
        mm = ModuleManager(module=module)
        mm.exists = Mock(return_value=False)
        mm.create_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True

    def test_tmsh_name_with_spaces(self):
        """Test that tmsh_name escapes regions that contain spaces."""
        set_module_args(dict(
            name='Test Space',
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
        mm = ModuleManager(module=module)
        assert mm.tmsh_name == '\\"/Common/Test Space\\"'

    def test_tmsh_name_without_spaces(self):
        """Test that tmsh_name does not escape regions without spaces."""
        set_module_args(dict(
            name='foobar',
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
        mm = ModuleManager(module=module)
        assert mm.tmsh_name == '/Common/foobar'

    def test_tmsh_name_with_custom_partition_and_spaces(self):
        """Test that tmsh_name includes custom partition and properly escapes spaces."""
        set_module_args(dict(
            name='My Region',
            partition='Production',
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
        mm = ModuleManager(module=module)
        assert mm.tmsh_name == '\\"/Production/My Region\\"'

    def test_create_on_device_with_spaces_in_name(self):
        """Test that create_on_device uses tmsh_name with escaped quotes in bash payload."""
        set_module_args(dict(
            name='Test Space Region',
            region_members=[
                dict(subnet='192.168.1.0/24')
            ],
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
        mm = ModuleManager(module=module)
        mm._set_changed_options()
        mock_resp = Mock()
        mock_resp.json.return_value = {}
        mock_resp.status = 200
        mock_api = Mock()
        mock_api.post.return_value = mock_resp
        mm.client._client = mock_api

        assert mm.create_on_device() is True
        call_payload = mm.client.api.post.call_args[1]['json']
        assert '\\"/Common/Test Space Region\\"' in call_payload['utilCmdArgs']

    def test_update_on_device_with_spaces_in_name(self):
        """Test that update_on_device uses tmsh_name with escaped quotes in bash payload."""
        set_module_args(dict(
            name='Test Space Region',
            region_members=[
                dict(subnet='192.168.1.0/24')
            ],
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
        mm = ModuleManager(module=module)
        mm._set_changed_options()
        mock_resp = Mock()
        mock_resp.json.return_value = {}
        mock_resp.status = 200
        mock_api = Mock()
        mock_api.post.return_value = mock_resp
        mm.client._client = mock_api

        assert mm.update_on_device() is True
        call_payload = mm.client.api.post.call_args[1]['json']
        assert '\\"/Common/Test Space Region\\"' in call_payload['utilCmdArgs']


class FakeResponse(object):
    def __init__(self, status=200, body=None, raises=False):
        self.status = status
        self.content = body
        self._body = body if body is not None else {}
        self._raises = raises

    def json(self):
        if self._raises:
            raise ValueError('no json')
        return self._body


PROVIDER = dict(server='localhost', password='password', user='admin')
MODULE = 'ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_region'
UTILS = 'ansible_collections.f5networks.f5_modules.plugins.module_utils'
URI = 'https://localhost:443/mgmt/tm/gtm/region/~Common~east'
BASH_URI = 'https://localhost:443/mgmt/tm/util/bash'
DEVICE = dict(
    name='east', partition='Common', description='Eastern customers', appService='/Common/dns.app/dns',
    regionMembers=[dict(name='country US'), dict(name='datacenter /Common/east-dc')],
)
ARGS = dict(
    name='east', description='Eastern customers', app_service='/Common/dns.app/dns',
    region_members=[dict(country='US'), dict(datacenter='east-dc')],
)


class TestRegionParameters(unittest.TestCase):
    def members(self, *members):
        return ModuleParameters(params=dict(partition='Common', region_members=list(members))).region_members

    def test_region_members_unset_and_empty(self):
        assert ModuleParameters(params=dict()).region_members is None
        assert self.members() == 'none'

    def test_every_member_type(self):
        assert self.members(
            dict(region='Foo'), dict(pool='web'), dict(datacenter='east-dc'), dict(isp='AOL'),
            dict(continent='Europe'), dict(continent='Elsewhere'), dict(country='Poland'),
            dict(geo_isp='Foo'), dict(subnet='10.0.0.0/8'), dict(state='US/Ohio'),
        ) == [
            'region /Common/Foo', 'pool /Common/web', 'datacenter /Common/east-dc', 'isp /Common/AOL',
            'continent EU', 'continent Elsewhere', 'country PL', 'geoip-isp Foo', 'subnet 10.0.0.0/8',
            'state US/Ohio',
        ]

    def test_negated_member(self):
        assert self.members(dict(country='US', negate=True), dict(pool='web', negate=False)) == [
            'not country US', 'pool /Common/web',
        ]

    def test_negate_with_several_options_raises(self):
        with pytest.raises(F5ModuleError, match='negate and more than one option'):
            self.members(dict(country='US', state='Ohio', negate=True))

    def test_invalid_subnet_raises(self):
        with pytest.raises(F5ModuleError, match='not a valid subnet'):
            self.members(dict(subnet='not-a-subnet'))
        assert ModuleParameters._test_subnet(None) is None

    def test_description_and_app_service_clearing(self):
        for name in ('description', 'app_service'):
            assert getattr(ModuleParameters(params={name: 'text'}), name) == 'text'
            assert getattr(ModuleParameters(params={name: ''}), name) == ''
            assert getattr(ModuleParameters(params={name: 'none'}), name) == ''
            assert getattr(ModuleParameters(params={}), name) is None

    def test_api_parameters(self):
        p = ApiParameters(params=DEVICE)
        assert p.description == 'Eastern customers'
        assert p.app_service == '/Common/dns.app/dns'
        assert p.region_members == ['country US', 'datacenter /Common/east-dc']
        assert ApiParameters(params=dict()).region_members is None


class TestRegionManager(unittest.TestCase):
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
        set_module_args(dict(provider=PROVIDER, **args))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode,
        )
        mm = ModuleManager(module=module)
        mm.client = MagicMock(provider=dict(server='localhost', server_port=443))
        return mm

    def existing(self, mm, device=None):
        mm.exists = Mock(return_value=True)
        mm.client.api.get = Mock(return_value=FakeResponse(200, dict(device or DEVICE)))
        mm.client.api.post = Mock(return_value=FakeResponse(200, {}))
        mm.client.api.patch = Mock(return_value=FakeResponse(200, {}))

    def test_create_runs_tmsh_then_sets_the_properties(self):
        mm = self.manager(**ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(200, {}))
        mm.client.api.patch = Mock(return_value=FakeResponse(200, {}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.post.call_args[0][0] == BASH_URI
        command = mm.client.api.post.call_args[1]['json']['utilCmdArgs']
        assert 'tmsh create gtm region /Common/east region-members add { country US datacenter /Common/east-dc }' in command
        assert 'Eastern customers' not in command
        assert mm.client.api.patch.call_args[0][0] == URI
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='Eastern customers', appService='/Common/dns.app/dns')
        assert results['description'] == 'Eastern customers'
        assert results['app_service'] == '/Common/dns.app/dns'

    def test_create_without_members_or_properties(self):
        mm = self.manager(name='east', description='none', app_service='')
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(200, {}))
        mm.client.api.patch = Mock()

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.post.call_args[1]['json']['utilCmdArgs'] == '-c "tmsh create gtm region /Common/east"'
        mm.client.api.patch.assert_not_called()

    def test_create_check_mode_does_not_write(self):
        mm = self.manager(_ansible_check_mode=True, **ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock()
        mm.client.api.patch = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.post.assert_not_called()
        mm.client.api.patch.assert_not_called()

    def test_idempotent_when_the_device_matches(self):
        mm = self.manager(**ARGS)
        self.existing(mm)

        assert mm.exec_module()['changed'] is False
        mm.client.api.post.assert_not_called()
        mm.client.api.patch.assert_not_called()

    def test_idempotent_when_clearing_properties_that_are_not_set(self):
        mm = self.manager(name='east', description='none', app_service='none')
        self.existing(mm, device=dict(name='east', partition='Common'))

        assert mm.exec_module()['changed'] is False

    def test_update_only_the_properties_does_not_run_tmsh(self):
        mm = self.manager(name='east', description='none', app_service='none')
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        mm.client.api.post.assert_not_called()
        assert mm.client.api.patch.call_args[0][0] == URI
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='', appService='')

    def test_update_members_and_properties(self):
        mm = self.manager(name='east', description='Western customers', region_members=[dict(continent='Europe')])
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        command = mm.client.api.post.call_args[1]['json']['utilCmdArgs']
        assert 'tmsh modify gtm region /Common/east region-members replace-all-with { continent EU }' in command
        assert mm.client.api.patch.call_args[1]['json'] == dict(description='Western customers')

    def test_update_removes_all_members(self):
        mm = self.manager(name='east', region_members=[])
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        command = mm.client.api.post.call_args[1]['json']['utilCmdArgs']
        assert 'tmsh modify gtm region /Common/east region-members none' in command
        mm.client.api.patch.assert_not_called()

    def test_update_check_mode_does_not_write(self):
        mm = self.manager(_ansible_check_mode=True, name='east', description='Western customers')
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        mm.client.api.patch.assert_not_called()

    def test_remove(self):
        mm = self.manager(name='east', state='absent')
        mm.exists = Mock(side_effect=[True, False])
        mm.client.api.delete = Mock(return_value=FakeResponse(200, {}))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.delete.call_args[0][0] == URI

    def test_remove_when_absent_does_nothing(self):
        mm = self.manager(name='east', state='absent')
        mm.exists = Mock(return_value=False)

        assert mm.exec_module()['changed'] is False

    def test_remove_check_mode(self):
        mm = self.manager(_ansible_check_mode=True, name='east', state='absent')
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.delete.assert_not_called()

    def test_remove_fails_when_the_region_remains(self):
        mm = self.manager(name='east', state='absent')
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock(return_value=FakeResponse(200, {}))

        with pytest.raises(F5ModuleError, match='Failed to delete'):
            mm.exec_module()

    def test_remove_from_device_error(self):
        mm = self.manager(name='east', state='absent')
        mm.client.api.delete = Mock(return_value=FakeResponse(500, 'cannot delete'))

        with pytest.raises(F5ModuleError, match='cannot delete'):
            mm.remove_from_device()

    def test_exists(self):
        mm = self.manager(name='east')
        mm.client.api.get = Mock(return_value=FakeResponse(404, dict(code=404)))
        assert mm.exists() is False
        mm.client.api.get = Mock(return_value=FakeResponse(200, {}))
        assert mm.exists() is True
        mm.client.api.get = Mock(return_value=FakeResponse(302, {}))
        assert mm.exists() is None
        mm.client.api.get = Mock(return_value=FakeResponse(500, dict(message='server down')))
        with pytest.raises(F5ModuleError, match='server down'):
            mm.exists()
        mm.client.api.get = Mock(return_value=FakeResponse(503, dict(code=503)))
        with pytest.raises(F5ModuleError):
            mm.exists()
        mm.client.api.get = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.exists()

    def test_run_tmsh_errors(self):
        mm = self.manager(name='east')
        mm.client.api.post = Mock(return_value=FakeResponse(200, dict(commandResult='syntax error')))
        with pytest.raises(F5ModuleError, match='syntax error'):
            mm.run_tmsh('tmsh list gtm region')
        mm.client.api.post = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.run_tmsh('tmsh list gtm region')
        mm.client.api.post = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.run_tmsh('tmsh list gtm region')

    def test_update_properties_on_device_errors(self):
        mm = self.manager(**ARGS)
        mm.changes = mm.changes.__class__(params=dict(description='x'))
        mm.client.api.patch = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.update_properties_on_device()
        mm.client.api.patch = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.update_properties_on_device()

    def test_read_current_from_device_errors(self):
        mm = self.manager(**ARGS)
        mm.client.api.get = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()
        mm.client.api.get = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.read_current_from_device()

    def test_deprecation_warnings_are_announced(self):
        mm = self.manager(**ARGS)
        mm.client.module = Mock()
        mm._announce_deprecations({'__warnings': [dict(msg='old', version='9.9')]})
        mm.client.module.deprecate.assert_called_once_with(msg='old', version='9.9')

    def test_a_dictionary_change_is_merged(self):
        mm = self.manager(**ARGS)
        with patch.object(Difference, 'compare', return_value=dict(description='x')):
            assert mm.should_update() is True
        assert mm.changes.description == 'x'

    def test_difference_without_a_device_value(self):
        assert Difference(ModuleParameters(params=dict(name='east'))).compare('name') == 'east'

    def test_difference_with_a_different_device_value(self):
        diff = Difference(ModuleParameters(params=dict(name='east')), ApiParameters(params=dict(name='west')))
        assert diff.compare('name') == 'east'

    def test_returning_changes_propagates_errors(self):
        class Broken(ReportableChanges):
            @property
            def description(self):
                raise ValueError('broken')

        with pytest.raises(ValueError, match='broken'):
            Broken(params=dict(description='x')).to_return()

    def test_main_exits_with_results(self):
        set_module_args(dict(provider=PROVIDER, name='east'))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(provider=PROVIDER, name='east'))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')

    @pytest.mark.filterwarnings('ignore::RuntimeWarning')
    def test_module_runs_as_a_script(self):
        set_module_args(dict(provider=PROVIDER, name='east', state='absent'))
        client = MagicMock()
        client.api.get.return_value = FakeResponse(404, dict(code=404))
        with patch(UTILS + '.bigip.F5RestClient', return_value=client):
            with patch(UTILS + '.icontrol.tmos_version'), patch(UTILS + '.teem.send_teem'):
                with pytest.raises(SystemExit):
                    runpy.run_module(MODULE, run_name='__main__')
